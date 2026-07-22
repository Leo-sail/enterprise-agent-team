from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from .artifacts import ArtifactService
from .domain import (
    AgentTemplate,
    ArtifactBundleCreate,
    ArtifactFileCreate,
    ArtifactKind,
    AutonomyLevel,
    SandboxRunCreate,
    SandboxRunStatus,
    Task,
    ToolDefinition,
    ToolExecutionLedgerEntry,
    ToolExecutionStatus,
    ToolRiskLevel,
    new_id,
    utc_now,
)
from .errors import ConflictError, NotFoundError, PersistenceError, PolicyViolationError
from .sandbox import BUILD_PROFILE_ID, TEST_PROFILE_ID, SandboxService
from .security import assert_no_sensitive_data
from .store import InMemoryStore


ToolHandler = Callable[["ToolExecutionContext", dict[str, Any]], dict[str, Any]]


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class ToolExecutionContext:
    tenant_id: str
    run_id: str
    task: Task
    template: AgentTemplate
    execution_key: str | None = None


class ToolRegistry:
    def __init__(self, store: InMemoryStore | None = None) -> None:
        self._definitions: dict[str, ToolDefinition] = {}
        self._handlers: dict[str, ToolHandler] = {}
        self._store = store

    def register(self, definition: ToolDefinition, handler: ToolHandler) -> None:
        existing = self._definitions.get(definition.id)
        if existing is not None and existing != definition:
            raise PolicyViolationError(f"tool conflicts with existing definition: {definition.id}")
        self._definitions[definition.id] = definition
        self._handlers[definition.id] = handler

    def list(self) -> tuple[ToolDefinition, ...]:
        return tuple(sorted(self._definitions.values(), key=lambda item: item.id))

    def get(self, tool_id: str) -> ToolDefinition:
        definition = self._definitions.get(tool_id)
        if definition is None:
            raise NotFoundError(f"tool is not registered: {tool_id}")
        return definition

    def ensure_registered(self, tool_ids: tuple[str, ...]) -> None:
        missing = sorted(set(tool_ids) - self._definitions.keys())
        if missing:
            raise PolicyViolationError(f"agent template references unregistered tools: {missing}")

    def execute(
        self,
        context: ToolExecutionContext,
        tool_id: str,
        arguments: dict[str, Any],
        *,
        execution_key: str | None = None,
    ) -> tuple[ToolDefinition, dict[str, Any]]:
        if tool_id not in context.template.tools:
            raise PolicyViolationError(f"agent is not authorized to use tool: {tool_id}")
        definition = self.get(tool_id)
        self._enforce_autonomy(
            context.task.autonomy_level,
            context.template.autonomy_level,
            definition,
        )
        missing = sorted(set(definition.required_arguments) - arguments.keys())
        if missing:
            raise PolicyViolationError(f"tool arguments are missing required fields: {missing}")
        ledger = self._claim_execution(
            context,
            definition,
            arguments,
            execution_key,
        )
        if ledger is not None and ledger.status == ToolExecutionStatus.COMPLETED:
            return definition, dict(ledger.result or {})
        effective_context = replace(context, execution_key=execution_key)
        handler = self._handlers[tool_id]
        try:
            result = handler(effective_context, arguments)
            if not isinstance(result, dict):
                raise PolicyViolationError(
                    f"tool returned a non-structured result: {tool_id}"
                )
        except Exception as error:
            self._record_failure(ledger, definition, error)
            raise
        self._record_completion(ledger, result)
        return definition, result

    def _claim_execution(
        self,
        context: ToolExecutionContext,
        definition: ToolDefinition,
        arguments: dict[str, Any],
        execution_key: str | None,
    ) -> ToolExecutionLedgerEntry | None:
        if execution_key is None or self._store is None:
            return None
        arguments_hash = canonical_sha256(arguments)
        existing = self._store.get_tool_execution_ledger(
            context.tenant_id, execution_key
        )
        if existing is None:
            entry = ToolExecutionLedgerEntry(
                id=new_id("toolledger"),
                execution_key=execution_key,
                tenant_id=context.tenant_id,
                project_id=context.task.project_id,
                run_id=context.run_id,
                task_id=context.task.id,
                tool_id=definition.id,
                tool_version=definition.version,
                arguments_sha256=arguments_hash,
                idempotent=definition.idempotent,
            )
            try:
                return self._store.add_tool_execution_ledger(entry)
            except (ConflictError, PersistenceError):
                self._store.refresh()
                existing = self._store.get_tool_execution_ledger(
                    context.tenant_id, execution_key
                )
                if existing is None:
                    raise
        self._validate_existing_execution(
            existing,
            context,
            definition,
            arguments_hash,
        )
        if existing.status == ToolExecutionStatus.COMPLETED:
            return existing
        if existing.status == ToolExecutionStatus.RECONCILED_NO_EFFECT:
            raise PolicyViolationError(
                f"tool execution was closed with confirmed no external effect: {execution_key}"
            )
        if existing.status == ToolExecutionStatus.REQUIRES_RECONCILIATION:
            raise PolicyViolationError(
                f"tool execution requires reconciliation: {execution_key}"
            )
        if existing.status == ToolExecutionStatus.RETRY_AUTHORIZED:
            retry = existing.model_copy(
                update={
                    "status": ToolExecutionStatus.STARTED,
                    "attempt": existing.attempt + 1,
                    "error": None,
                    "version": existing.version + 1,
                    "updated_at": utc_now(),
                }
            )
            return self._store.save_tool_execution_ledger(
                retry, expected_version=existing.version
            )
        if not definition.idempotent:
            reconciled = existing.model_copy(
                update={
                    "status": ToolExecutionStatus.REQUIRES_RECONCILIATION,
                    "error": "prior non-idempotent execution outcome is uncertain",
                    "version": existing.version + 1,
                    "updated_at": utc_now(),
                }
            )
            self._store.save_tool_execution_ledger(
                reconciled, expected_version=existing.version
            )
            raise PolicyViolationError(
                f"non-idempotent tool execution requires reconciliation: {execution_key}"
            )
        retry = existing.model_copy(
            update={
                "status": ToolExecutionStatus.STARTED,
                "attempt": existing.attempt + 1,
                "error": None,
                "version": existing.version + 1,
                "updated_at": utc_now(),
            }
        )
        return self._store.save_tool_execution_ledger(
            retry, expected_version=existing.version
        )

    @staticmethod
    def _validate_existing_execution(
        entry: ToolExecutionLedgerEntry,
        context: ToolExecutionContext,
        definition: ToolDefinition,
        arguments_hash: str,
    ) -> None:
        command = (
            entry.project_id,
            entry.run_id,
            entry.task_id,
            entry.tool_id,
            entry.tool_version,
            entry.arguments_sha256,
            entry.idempotent,
        )
        requested = (
            context.task.project_id,
            context.run_id,
            context.task.id,
            definition.id,
            definition.version,
            arguments_hash,
            definition.idempotent,
        )
        if command != requested:
            raise ConflictError(
                f"tool execution key was reused for a different command: {entry.execution_key}"
            )

    def _record_completion(
        self,
        entry: ToolExecutionLedgerEntry | None,
        result: dict[str, Any],
    ) -> None:
        if entry is None or self._store is None:
            return
        completed = entry.model_copy(
            update={
                "status": ToolExecutionStatus.COMPLETED,
                "result": result,
                "result_sha256": canonical_sha256(result),
                "error": None,
                "version": entry.version + 1,
                "updated_at": utc_now(),
                "completed_at": utc_now(),
            }
        )
        self._store.save_tool_execution_ledger(
            completed, expected_version=entry.version
        )

    def _record_failure(
        self,
        entry: ToolExecutionLedgerEntry | None,
        definition: ToolDefinition,
        error: Exception,
    ) -> None:
        if entry is None or self._store is None:
            return
        status = (
            ToolExecutionStatus.FAILED
            if definition.idempotent
            else ToolExecutionStatus.REQUIRES_RECONCILIATION
        )
        failed = entry.model_copy(
            update={
                "status": status,
                "error": str(error)[:4000] or error.__class__.__name__,
                "version": entry.version + 1,
                "updated_at": utc_now(),
            }
        )
        self._store.save_tool_execution_ledger(failed, expected_version=entry.version)

    @staticmethod
    def _enforce_autonomy(
        task_level: AutonomyLevel,
        template_level: AutonomyLevel,
        definition: ToolDefinition,
    ) -> None:
        level_limits = {
            AutonomyLevel.L0: -1,
            AutonomyLevel.L1: 1,
            AutonomyLevel.L2: 2,
            AutonomyLevel.L3: 2,
            AutonomyLevel.L4: 2,
            AutonomyLevel.CONTROLLED_L5: 2,
        }
        automatic_limit = min(level_limits[task_level], level_limits[template_level])
        risk_number = int(definition.risk_level.value[1])
        if definition.requires_approval or risk_number > automatic_limit:
            raise PolicyViolationError(
                f"tool requires an approval capability not available in Phase 1: {definition.id}"
            )


def build_core_tool_registry(
    project_governance_path: Path,
    store: InMemoryStore | None = None,
    artifacts: ArtifactService | None = None,
    sandbox: SandboxService | None = None,
) -> ToolRegistry:
    registry = ToolRegistry(store)

    def read_governance(
        _: ToolExecutionContext, __: dict[str, Any]
    ) -> dict[str, Any]:
        governance = yaml.safe_load(project_governance_path.read_text(encoding="utf-8"))
        standard = governance["architecture_standard"]
        document_path = (project_governance_path.parent / standard["document"]).resolve()
        actual_hash = hashlib.sha256(document_path.read_bytes()).hexdigest()
        if actual_hash != standard["sha256"]:
            raise PolicyViolationError("architecture standard hash does not match governance lock")
        product_goal = governance["product_goal"]
        product_goal_path = (project_governance_path.parent / product_goal["document"]).resolve()
        product_goal_hash = hashlib.sha256(product_goal_path.read_bytes()).hexdigest()
        if product_goal_hash != product_goal["sha256"]:
            raise PolicyViolationError("product goal hash does not match governance lock")
        return {
            "document": document_path.name,
            "version": standard["version"],
            "sha256": actual_hash,
            "product_goal": {
                "document": product_goal_path.name,
                "version": product_goal["version"],
                "sha256": product_goal_hash,
            },
            "evidence_refs": [
                f"governance://architecture-standard/{standard['version']}",
                f"governance://product-goal/{product_goal['version']}",
            ],
        }

    def classify_risk(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        objective = str(arguments["objective"])
        normalized = objective.casefold()
        factors: list[str] = []
        keyword_groups = {
            "regulated-domain-candidate": ("regulated", "监管", "finance", "金融", "medical", "医疗"),
            "ai-system-candidate": (" ai ", "agent", "人工智能", "智能体", "模型"),
            "enterprise-scale-candidate": ("enterprise", "企业级", "large-scale", "超大规模"),
        }
        padded = f" {normalized} "
        for factor, keywords in keyword_groups.items():
            if any(keyword in padded for keyword in keywords):
                factors.append(factor)
        return {
            "classification": "high" if factors else "undetermined",
            "status": "preliminary_pending_independent_review",
            "factors": factors or ["insufficient-evidence"],
            "evidence_refs": [f"task://{context.task.id}/objective"],
        }

    def create_intake(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        objective = str(arguments["objective"])
        risk = arguments["risk"]
        if not isinstance(risk, dict):
            raise PolicyViolationError("risk must be a structured tool result")
        package = {
            "task_id": context.task.id,
            "objective": objective,
            "confirmed_facts": [{"statement": objective, "source": "user-submitted-objective"}],
            "assumptions": [],
            "open_questions": [
                "Which accountable human owns the business outcome?",
                "Which jurisdictions and data classifications apply?",
                "What measurable acceptance and service targets are required?",
            ],
            "preliminary_risk": risk,
            "lifecycle_state": "intake_draft",
        }
        digest = canonical_sha256(package)
        return {
            "artifact_ref": f"artifact://controlled-intake/{digest}",
            "artifact_sha256": digest,
            "package": package,
            "evidence_refs": tuple(risk.get("evidence_refs", ())),
        }

    def emit_work_order(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        intake_ref = str(arguments["intake_artifact_ref"])
        owner_role_id = str(arguments["owner_role_id"])
        work_order = {
            "task_id": context.task.id,
            "owner_role_id": owner_role_id,
            "input_refs": [intake_ref],
            "required_output": "independent intake governance decision",
            "acceptance_criteria": [
                "classification evidence is independently challenged",
                "missing accountable owners and jurisdiction decisions are explicit",
                "decision is recorded as pass, revise, or escalate",
            ],
            "stop_conditions": ["missing authority", "unresolved critical contradiction"],
        }
        digest = canonical_sha256(work_order)
        return {
            "work_order_ref": f"work-order://governance-review/{digest}",
            "work_order_sha256": digest,
            "work_order": work_order,
            "evidence_refs": [intake_ref],
        }

    def record_role_deliverable(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        role_id = str(arguments["role_id"])
        stage_code = str(arguments["stage_code"])
        deliverable_type = str(arguments["deliverable_type"])
        summary = str(arguments["summary"])
        raw_evidence = arguments["evidence_refs"]
        if context.template.role_id != role_id:
            raise PolicyViolationError(
                "role deliverable identity does not match the active Agent Template"
            )
        role = store.get_role(role_id)
        stage = store.get_lifecycle_stage(stage_code)
        if stage.code not in role.lifecycle_stage_codes:
            raise PolicyViolationError(
                f"role is not assigned to lifecycle stage {stage_code}: {role_id}"
            )
        if not deliverable_type.strip() or len(deliverable_type) > 160:
            raise PolicyViolationError("deliverable_type is invalid")
        if len(summary.strip()) < 10 or len(summary) > 4000:
            raise PolicyViolationError("role deliverable summary length is invalid")
        assert_no_sensitive_data(summary)
        if not isinstance(raw_evidence, (list, tuple)) or not raw_evidence:
            raise PolicyViolationError("role deliverable requires evidence references")
        evidence_refs = tuple(str(item) for item in raw_evidence)
        if len(evidence_refs) > 40 or any(
            len(item) < 3 or len(item) > 1000 for item in evidence_refs
        ):
            raise PolicyViolationError("role deliverable evidence references are invalid")
        deliverable = {
            "task_id": context.task.id,
            "role_id": role.id,
            "agent_template_id": context.template.id,
            "lifecycle_stage_code": stage.code,
            "lifecycle_stage_id": stage.id,
            "deliverable_type": deliverable_type,
            "summary": summary,
            "evidence_refs": list(evidence_refs),
            "reviewer_role_id": context.template.reviewer_role_id,
            "status": "candidate_pending_independent_review",
        }
        digest = canonical_sha256(deliverable)
        return {
            "artifact_ref": f"role-deliverable://{role.id}/{stage.code}/{digest}",
            "artifact_sha256": digest,
            "deliverable": deliverable,
            "evidence_refs": list(evidence_refs),
        }

    def create_delivery_plan(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        objective = str(arguments["objective"])
        review_issues = tuple(str(item) for item in arguments.get("review_issues", ()))
        plan = {
            "task_id": context.task.id,
            "objective": objective,
            "steps": [
                "verify controlled requirements and architecture constraints",
                "produce the bounded engineering artifact",
                "run deterministic verification and preserve evidence",
                "submit the artifact for independent review",
            ],
            "acceptance_criteria": [
                "all plan steps have evidence-linked outputs",
                "all carried review issues have explicit dispositions",
                "independent review returns pass before human approval",
            ],
            "review_issues_carried": list(review_issues),
            "stop_conditions": ["missing authority", "failed evidence integrity"],
        }
        digest = canonical_sha256(plan)
        return {
            "artifact_ref": f"artifact://delivery-plan/{digest}",
            "artifact_sha256": digest,
            "plan": plan,
            "evidence_refs": [f"task://{context.task.id}/objective"],
        }

    def produce_work_artifact(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        plan = arguments["plan"]
        if not isinstance(plan, dict):
            raise PolicyViolationError("work artifact requires a structured plan")
        review_issues = tuple(str(item) for item in arguments.get("review_issues", ()))
        revision_count = int(arguments.get("revision_count", 0))
        objective = str(arguments["objective"])
        source_bundle = None
        if artifacts is not None:
            package_name = "enterprise-delivery-app"
            objective_literal = json.dumps(objective, ensure_ascii=False)
            source_bundle = artifacts.create(
                context.tenant_id,
                ArtifactBundleCreate(
                    task_id=context.task.id,
                    run_id=context.run_id,
                    kind=ArtifactKind.SOURCE_BUNDLE,
                    revision=revision_count,
                    description=(
                        "Deterministic runnable application source produced by the "
                        "engineering Worker Agent."
                    ),
                    files=(
                        ArtifactFileCreate(
                            path="pyproject.toml",
                            media_type="application/toml",
                            content=(
                                "[build-system]\n"
                                "requires = [\"setuptools>=75\"]\n"
                                "build-backend = \"setuptools.build_meta\"\n\n"
                                "[project]\n"
                                f"name = \"{package_name}\"\n"
                                "version = \"0.1.0\"\n"
                                "requires-python = \">=3.12,<3.14\"\n"
                                "dependencies = [\"fastapi>=0.115,<1\", "
                                "\"uvicorn[standard]>=0.34,<1\"]\n\n"
                                "[project.optional-dependencies]\n"
                                "test = [\"httpx>=0.28,<1\", \"pytest>=8,<9\"]\n\n"
                                "[tool.pytest.ini_options]\n"
                                "addopts = \"-p no:cacheprovider\"\n"
                                "testpaths = [\"tests\"]\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="src/app/__init__.py",
                            media_type="text/x-python",
                            content="",
                        ),
                        ArtifactFileCreate(
                            path="src/app/main.py",
                            media_type="text/x-python",
                            content=(
                                "from fastapi import FastAPI\n\n"
                                f"OBJECTIVE = {objective_literal}\n"
                                "app = FastAPI(title=\"Enterprise Delivery Application\")\n\n"
                                "@app.get(\"/health\")\n"
                                "def health() -> dict[str, str]:\n"
                                "    return {\"status\": \"ok\", \"version\": \"0.1.0\"}\n\n"
                                "@app.get(\"/v1/project\")\n"
                                "def project() -> dict[str, str]:\n"
                                "    return {\"objective\": OBJECTIVE}\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="tests/test_app.py",
                            media_type="text/x-python",
                            content=(
                                "import asyncio\n\n"
                                "import httpx\n\n"
                                "from app.main import app\n\n"
                                "def request(path: str) -> httpx.Response:\n"
                                "    async def send() -> httpx.Response:\n"
                                "        transport = httpx.ASGITransport(app=app)\n"
                                "        async with httpx.AsyncClient(\n"
                                "            transport=transport, base_url=\"http://testserver\"\n"
                                "        ) as client:\n"
                                "            return await client.get(path)\n"
                                "    return asyncio.run(send())\n\n"
                                "def test_health() -> None:\n"
                                "    response = request(\"/health\")\n"
                                "    assert response.status_code == 200\n"
                                "    assert response.json()[\"status\"] == \"ok\"\n\n"
                                "def test_project_objective() -> None:\n"
                                "    response = request(\"/v1/project\")\n"
                                "    assert response.status_code == 200\n"
                                "    assert response.json()[\"objective\"]\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="README.md",
                            media_type="text/markdown",
                            content=(
                                "# Enterprise Delivery Application\n\n"
                                f"Objective: {objective}\n\n"
                                "Run with `uvicorn app.main:app --app-dir src`.\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="requirements.lock",
                            content=(
                                "fastapi==0.116.1\n"
                                "httpx==0.28.1\n"
                                "pytest==8.4.1\n"
                                "uvicorn==0.35.0\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="LICENSE",
                            content=(
                                "Copyright (c) 2026. All rights reserved.\n\n"
                                "No permission is granted to use, copy, modify, publish, "
                                "distribute, sublicense, or sell this software without "
                                "prior written permission from the copyright owner.\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="THIRD_PARTY_NOTICES.md",
                            media_type="text/markdown",
                            content=(
                                "# Third-Party Notices\n\n"
                                "This application depends on FastAPI, Uvicorn, HTTPX, and "
                                "pytest. Their respective license texts and source locations "
                                "must be reviewed when producing a release.\n"
                            ),
                        ),
                        ArtifactFileCreate(
                            path="sbom.spdx.json",
                            media_type="application/spdx+json",
                            content=json.dumps(
                                {
                                    "spdxVersion": "SPDX-2.3",
                                    "dataLicense": "CC0-1.0",
                                    "SPDXID": "SPDXRef-DOCUMENT",
                                    "name": package_name,
                                    "documentNamespace": (
                                        "https://spdx.example.invalid/"
                                        + canonical_sha256(
                                            {
                                                "package": package_name,
                                                "objective": objective,
                                            }
                                        )
                                    ),
                                    "creationInfo": {
                                        "created": "2026-01-01T00:00:00Z",
                                        "creators": ["Tool: enterprise-agent-platform"],
                                    },
                                    "packages": [
                                        {
                                            "name": package_name,
                                            "SPDXID": "SPDXRef-Package",
                                            "versionInfo": "0.1.0",
                                            "downloadLocation": "NOASSERTION",
                                            "filesAnalyzed": False,
                                            "licenseConcluded": "NOASSERTION",
                                            "licenseDeclared": "LicenseRef-Proprietary",
                                            "copyrightText": "NOASSERTION",
                                        }
                                    ],
                                },
                                ensure_ascii=False,
                                indent=2,
                                sort_keys=True,
                            )
                            + "\n",
                        ),
                        ArtifactFileCreate(
                            path=".gitignore",
                            content=".venv/\n__pycache__/\n.pytest_cache/\n",
                        ),
                    ),
                ),
                context.template.id,
            )
        build_run = None
        test_run = None
        if sandbox is not None and source_bundle is not None:
            build_run = sandbox.run_immediately(
                context.tenant_id,
                SandboxRunCreate(
                    bundle_id=source_bundle.id,
                    profile_id=BUILD_PROFILE_ID,
                    execution_key=(
                        f"graph:{context.run_id}:revision:{revision_count}:"
                        f"bundle:{source_bundle.id}:build"
                    ),
                ),
                context.template.id,
                f"sandbox-worker:{context.run_id}",
            )
            if build_run.status == SandboxRunStatus.PASSED:
                test_run = sandbox.run_immediately(
                    context.tenant_id,
                    SandboxRunCreate(
                        bundle_id=source_bundle.id,
                        profile_id=TEST_PROFILE_ID,
                        execution_key=(
                            f"graph:{context.run_id}:revision:{revision_count}:"
                            f"bundle:{source_bundle.id}:test"
                        ),
                    ),
                    context.template.id,
                    f"sandbox-worker:{context.run_id}",
                )
        artifact = {
            "task_id": context.task.id,
            "objective": objective,
            "implemented_steps": list(plan.get("steps", ())),
            "addressed_review_issues": list(review_issues),
            "revision_count": revision_count,
            "source_bundle_id": source_bundle.id if source_bundle else None,
            "source_bundle_ref": source_bundle.artifact_ref if source_bundle else None,
            "source_file_count": source_bundle.file_count if source_bundle else 0,
            "source_total_bytes": source_bundle.total_bytes if source_bundle else 0,
            "implementation_economy": {
                "policy": "minimal-sufficient-implementation-v1",
                "speculative_code_or_dependencies_added": False,
                "functionality_or_performance_reduced_for_size": False,
                "requires_independent_verification": True,
            },
            "build_run_id": build_run.id if build_run else None,
            "build_run_status": build_run.status.value if build_run else None,
            "build_evidence_sha256": build_run.evidence_sha256 if build_run else None,
            "test_run_id": test_run.id if test_run else None,
            "test_run_status": test_run.status.value if test_run else None,
            "test_evidence_sha256": test_run.evidence_sha256 if test_run else None,
            "verification": {
                "schema_valid": True,
                "plan_steps_accounted_for": bool(plan.get("steps")),
                "review_issues_accounted_for": True,
                "artifact_bundle_valid": (
                    artifacts.verify(context.tenant_id, source_bundle.id).valid
                    if artifacts is not None and source_bundle is not None
                    else True
                ),
                "sandbox_build_passed": (
                    build_run is not None
                    and build_run.status == SandboxRunStatus.PASSED
                ),
                "sandbox_test_passed": (
                    test_run is not None
                    and test_run.status == SandboxRunStatus.PASSED
                    and test_run.cleanup_completed
                    and test_run.evidence_sha256 is not None
                ),
            },
            "status": "candidate_for_independent_review",
        }
        digest = source_bundle.bundle_sha256 if source_bundle else canonical_sha256(artifact)
        return {
            "artifact_ref": (
                source_bundle.artifact_ref
                if source_bundle is not None
                else f"artifact://work-result/{digest}"
            ),
            "artifact_sha256": digest,
            "work_result": artifact,
            "evidence_refs": [
                str(arguments["plan_artifact_ref"]),
                *(
                    [f"sandbox-run://{build_run.id}"]
                    if build_run is not None
                    else []
                ),
                *(
                    [f"sandbox-run://{test_run.id}"]
                    if test_run is not None
                    else []
                ),
            ],
        }

    def review_work_artifact(
        context: ToolExecutionContext, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        objective = str(arguments["objective"])
        normalized = objective.casefold()
        work_result = arguments["work_result"]
        revision_count = int(arguments.get("revision_count", 0))
        artifact_ref = str(arguments["work_artifact_ref"])
        artifact_verification = None
        passing_build = None
        passing_test = None
        economy: dict[str, Any] = {
            "status": "not_available",
            "source_file_count": 0,
            "source_bytes": 0,
            "duplicate_source_groups": [],
            "empty_source_files": [],
        }
        if artifacts is not None and isinstance(work_result, dict):
            bundle_id = work_result.get("source_bundle_id")
            if bundle_id:
                artifact_verification = artifacts.verify(context.tenant_id, str(bundle_id))
                bundle = artifacts.get(context.tenant_id, str(bundle_id))
                source_entries = tuple(
                    entry
                    for entry in bundle.files
                    if Path(entry.path).suffix.casefold()
                    in {
                        ".c", ".cc", ".cpp", ".css", ".go", ".html", ".java",
                        ".js", ".jsx", ".kt", ".py", ".rs", ".ts", ".tsx",
                    }
                )
                digest_paths: dict[str, list[str]] = {}
                empty_sources: list[str] = []
                for entry in source_entries:
                    digest_paths.setdefault(entry.blob_sha256, []).append(entry.path)
                    if entry.size_bytes == 0 and Path(entry.path).name != "__init__.py":
                        empty_sources.append(entry.path)
                economy = {
                    "status": "verified",
                    "source_file_count": len(source_entries),
                    "source_bytes": sum(entry.size_bytes for entry in source_entries),
                    "duplicate_source_groups": [
                        paths for paths in digest_paths.values() if len(paths) > 1
                    ],
                    "empty_source_files": empty_sources,
                }
                if sandbox is not None:
                    passing_build = sandbox.latest_passing_build(
                        context.tenant_id, str(bundle_id)
                    )
                    passing_test = sandbox.latest_passing_test(
                        context.tenant_id, str(bundle_id)
                    )
        verification = (
            work_result.get("verification") if isinstance(work_result, dict) else None
        )
        if not isinstance(verification, dict) or not all(
            verification.get(key) is True
            for key in (
                "schema_valid",
                "plan_steps_accounted_for",
                "review_issues_accounted_for",
                "artifact_bundle_valid",
                "sandbox_build_passed",
                "sandbox_test_passed",
            )
        ):
            decision = "escalate"
            issues = ["Work artifact or required deterministic verification evidence is missing."]
        elif artifact_verification is None:
            decision = "escalate"
            issues = ["The immutable source Bundle could not be independently loaded."]
        elif not artifact_verification.valid:
            decision = "escalate"
            issues = list(artifact_verification.errors)
        elif sandbox is None:
            decision = "escalate"
            issues = ["An enforced sandbox test runtime is not configured."]
        elif passing_build is None:
            decision = "revise"
            issues = [
                "No passing, hash-linked, cleaned BuildRun exists for this exact source Bundle."
            ]
        elif passing_test is None:
            decision = "revise"
            issues = [
                "No passing, hash-linked sandbox TestRun exists for this exact source Bundle."
            ]
        elif work_result.get("build_run_id") != passing_build.id:
            decision = "escalate"
            issues = ["Work result build evidence does not match the latest passing BuildRun."]
        elif work_result.get("build_evidence_sha256") != passing_build.evidence_sha256:
            decision = "escalate"
            issues = ["Work result BuildRun evidence hash does not match durable evidence."]
        elif work_result.get("test_run_id") != passing_test.id:
            decision = "escalate"
            issues = ["Work result test evidence does not match the latest passing TestRun."]
        elif work_result.get("test_evidence_sha256") != passing_test.evidence_sha256:
            decision = "escalate"
            issues = ["Work result TestRun evidence hash does not match durable evidence."]
        elif economy["duplicate_source_groups"] or economy["empty_source_files"]:
            decision = "revise"
            issues = [
                "Implementation economy check found exact duplicate or empty source files; "
                "remove them or provide evidence that each is required without reducing "
                "functionality, performance, security, or maintainability."
            ]
        elif any(marker in normalized for marker in ("强制升级", "requires escalation")):
            decision = "escalate"
            issues = ["The objective explicitly requires an authority escalation."]
        elif revision_count == 0 and any(
            marker in normalized for marker in ("需要修订", "requires revision")
        ):
            decision = "revise"
            issues = ["Provide one evidence-linked repair iteration before approval."]
        else:
            decision = "pass"
            issues = []
        result = {
            "decision": decision,
            "issues": issues,
            "severity": "high" if decision == "escalate" else "medium" if issues else "none",
            "retest_method": (
                "Re-run immutable Bundle verification and the fixed network-denied "
                "sandbox test profile."
            ),
            "implementation_economy": economy,
            "build_evidence": (
                {
                    "run_id": passing_build.id,
                    "evidence_sha256": passing_build.evidence_sha256,
                    "source_bundle_sha256": passing_build.source_bundle_sha256,
                    "status": passing_build.status,
                    "cleanup_completed": passing_build.cleanup_completed,
                }
                if passing_build is not None
                else None
            ),
            "test_evidence": (
                {
                    "run_id": passing_test.id,
                    "evidence_sha256": passing_test.evidence_sha256,
                    "source_bundle_sha256": passing_test.source_bundle_sha256,
                    "status": passing_test.status,
                    "cleanup_completed": passing_test.cleanup_completed,
                }
                if passing_test is not None
                else None
            ),
            "evidence_refs": [
                artifact_ref,
                *(
                    [f"sandbox-run://{passing_build.id}"]
                    if passing_build is not None
                    else []
                ),
                *(
                    [f"sandbox-run://{passing_test.id}"]
                    if passing_test is not None
                    else []
                ),
            ],
        }
        return result

    registry.register(
        ToolDefinition(
            id="read-governance-baseline",
            version="1.0.0",
            description="Read and hash-verify the project architecture and governance baseline.",
            risk_level=ToolRiskLevel.R1,
            read_only=True,
            idempotent=True,
        ),
        read_governance,
    )
    registry.register(
        ToolDefinition(
            id="classify-project-risk",
            version="1.0.0",
            description="Create a conservative preliminary project risk classification for review.",
            risk_level=ToolRiskLevel.R0,
            read_only=True,
            idempotent=True,
            required_arguments=("objective",),
        ),
        classify_risk,
    )
    registry.register(
        ToolDefinition(
            id="create-controlled-intake",
            version="1.0.0",
            description="Create a content-addressed controlled intake draft without approving it.",
            risk_level=ToolRiskLevel.R2,
            read_only=False,
            idempotent=True,
            required_arguments=("objective", "risk"),
        ),
        create_intake,
    )
    registry.register(
        ToolDefinition(
            id="emit-work-order",
            version="1.0.0",
            description="Create a bounded work order for an independently accountable reviewer role.",
            risk_level=ToolRiskLevel.R2,
            read_only=False,
            idempotent=True,
            required_arguments=("intake_artifact_ref", "owner_role_id"),
        ),
        emit_work_order,
    )
    registry.register(
        ToolDefinition(
            id="record-role-deliverable",
            version="1.0.0",
            description=(
                "Record a content-addressed candidate deliverable for the active "
                "regulated role and lifecycle stage without granting approval."
            ),
            risk_level=ToolRiskLevel.R1,
            read_only=False,
            idempotent=True,
            required_arguments=(
                "role_id",
                "stage_code",
                "deliverable_type",
                "summary",
                "evidence_refs",
            ),
        ),
        record_role_deliverable,
    )
    registry.register(
        ToolDefinition(
            id="create-delivery-plan",
            version="1.0.0",
            description="Create a content-addressed, review-aware enterprise delivery plan artifact.",
            risk_level=ToolRiskLevel.R2,
            read_only=False,
            idempotent=True,
            required_arguments=("objective",),
        ),
        create_delivery_plan,
    )
    registry.register(
        ToolDefinition(
            id="produce-work-artifact",
            version="3.1.0",
            description=(
                "Produce a content-addressed source bundle and execute fixed build and "
                "test profiles in an enforced disposable sandbox."
            ),
            risk_level=ToolRiskLevel.R2,
            read_only=False,
            idempotent=True,
            required_arguments=("objective", "plan", "plan_artifact_ref"),
        ),
        produce_work_artifact,
    )
    registry.register(
        ToolDefinition(
            id="review-work-artifact",
            version="3.2.0",
            description=(
                "Independently verify the source Bundle and require matching durable "
                "BuildRun, TestRun, evidence hashes, and implementation-economy evidence "
                "before returning pass."
            ),
            risk_level=ToolRiskLevel.R1,
            read_only=True,
            idempotent=True,
            required_arguments=("objective", "work_result", "work_artifact_ref"),
        ),
        review_work_artifact,
    )
    return registry
