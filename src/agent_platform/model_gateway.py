from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from collections.abc import Mapping
from typing import Protocol

from .domain import (
    AgentInstance,
    AgentTemplate,
    HarnessActionType,
    HarnessModelAction,
    IntentType,
    OptimizationCandidateTaskPacket,
    LifecycleWorkstreamTaskPacket,
    ModelInvocation,
    ModelInvocationEvent,
    ModelInvocationStatus,
    ModelInvocationSubmit,
    Task,
    utc_now,
)
from .errors import ModelInvocationRequired, PolicyViolationError
from .store import InMemoryStore


@dataclass(frozen=True)
class HarnessModelContext:
    run_id: str
    task: Task
    instance: AgentInstance
    template: AgentTemplate
    intent_type: IntentType
    model_id: str
    routing_policy_version: int
    compiled_prompt: str
    iteration: int
    observations: tuple[dict, ...]


class ModelGateway(Protocol):
    def decide(self, context: HarnessModelContext) -> HarnessModelAction: ...


class RoutedModelGateway:
    """Dispatch model decisions to an already-approved logical model backend."""

    def __init__(self, backends: Mapping[str, ModelGateway]) -> None:
        self._backends = dict(backends)

    def decide(self, context: HarnessModelContext) -> HarnessModelAction:
        backend = self._backends.get(context.model_id)
        if backend is None:
            raise PolicyViolationError(f"no execution backend is registered for model: {context.model_id}")
        return backend.decide(context)


class HostMediatedModelGateway:
    """Pause Harness execution until the active Codex or Claude Code host submits an action."""

    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def decide(self, context: HarnessModelContext) -> HarnessModelAction:
        observations = self._deduplicate_observations(context.observations)
        request_payload = {
            "project_id": context.task.project_id,
            "run_id": context.run_id,
            "task_id": context.task.id,
            "agent_instance_id": context.instance.id,
            "template_id": context.template.id,
            "model_id": context.model_id,
            "iteration": context.iteration,
            "compiled_prompt": context.compiled_prompt,
            "task_objective": context.task.objective,
            "assignment": context.instance.assignment,
            "observations": observations,
            "allowed_tool_ids": context.template.tools,
        }
        encoded = json.dumps(
            request_payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
        request_sha256 = hashlib.sha256(encoded).hexdigest()
        context_character_count = (
            len(context.compiled_prompt)
            + len(context.task.objective)
            + len(context.instance.assignment)
            + len(
                json.dumps(
                    observations,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                    default=str,
                )
            )
            + sum(len(tool_id) for tool_id in context.template.tools)
        )
        existing = self._store.find_model_invocation_by_request(
            context.task.tenant_id,
            request_sha256,
        )
        if existing is not None:
            if (
                existing.status == ModelInvocationStatus.COMPLETED
                and existing.submitted_action is not None
            ):
                return existing.submitted_action
            raise ModelInvocationRequired(existing.id)
        invocation_id = f"modelinvk_{request_sha256[:32]}"
        invocation = ModelInvocation(
            id=invocation_id,
            tenant_id=context.task.tenant_id,
            project_id=context.task.project_id,
            run_id=context.run_id,
            task_id=context.task.id,
            agent_instance_id=context.instance.id,
            template_id=context.template.id,
            model_id=context.model_id,
            iteration=context.iteration,
            request_sha256=request_sha256,
            compiled_prompt=context.compiled_prompt,
            task_objective=context.task.objective,
            assignment=context.instance.assignment,
            observations=observations,
            allowed_tool_ids=context.template.tools,
            context_character_count=context_character_count,
            estimated_input_tokens=(context_character_count + 3) // 4,
            original_observation_count=len(context.observations),
            deduplicated_observation_count=len(observations),
        )
        saved, _ = self._store.add_model_invocation_with_event(
            invocation,
            actor_id="host-model-gateway",
        )
        raise ModelInvocationRequired(saved.id)

    @staticmethod
    def _deduplicate_observations(
        observations: tuple[dict, ...],
    ) -> tuple[dict, ...]:
        unique: list[dict] = []
        seen: set[str] = set()
        for observation in observations:
            digest = hashlib.sha256(
                json.dumps(
                    observation,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                    default=str,
                ).encode("utf-8")
            ).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            unique.append(observation)
        return tuple(unique)


class ModelInvocationService:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def get(self, tenant_id: str, invocation_id: str) -> ModelInvocation:
        return self._store.get_model_invocation(tenant_id, invocation_id)

    def list(
        self,
        tenant_id: str,
        *,
        status: ModelInvocationStatus | None = None,
    ) -> tuple[ModelInvocation, ...]:
        return self._store.list_model_invocations(tenant_id, status=status)

    def events(
        self, tenant_id: str, invocation_id: str
    ) -> tuple[ModelInvocationEvent, ...]:
        return self._store.list_model_invocation_events(tenant_id, invocation_id)

    def submit(
        self,
        tenant_id: str,
        invocation_id: str,
        request: ModelInvocationSubmit,
        actor_id: str,
    ) -> ModelInvocation:
        current = self._store.get_model_invocation(tenant_id, invocation_id)
        if current.status != ModelInvocationStatus.PENDING:
            raise PolicyViolationError(
                f"model invocation is not pending: {current.status}"
            )
        if request.expected_version != current.version:
            raise PolicyViolationError("model invocation expected_version is stale")
        action = request.action
        if (
            action.action_type == HarnessActionType.TOOL_CALL
            and action.tool_id not in current.allowed_tool_ids
        ):
            raise PolicyViolationError(
                f"host model requested a tool outside the active template: {action.tool_id}"
            )
        updated = current.model_copy(
            update={
                "status": ModelInvocationStatus.COMPLETED,
                "submitted_action": action,
                "submitted_by": actor_id,
                "completed_at": utc_now(),
                "version": current.version + 1,
            }
        )
        saved, _ = self._store.save_model_invocation_with_event(
            updated,
            expected_version=current.version,
            actor_id=actor_id,
        )
        return saved


class DeterministicIntakeGateway:
    """Development gateway proving Harness behavior without external model execution."""

    def decide(self, context: HarnessModelContext) -> HarnessModelAction:
        if context.template.id != "project-intake-v1":
            return self._decide_regulated_workstream(context)

        observations = context.observations
        if not observations:
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.15,
                reason="Verify the locked governance baseline before processing the objective.",
                tool_id="read-governance-baseline",
            )
        if len(observations) == 1:
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.35,
                reason="Classify preliminary risk from the controlled objective.",
                tool_id="classify-project-risk",
                arguments={"objective": context.task.objective},
            )
        if len(observations) == 2:
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.6,
                reason="Create a structured intake draft from verified governance and risk results.",
                tool_id="create-controlled-intake",
                arguments={
                    "objective": context.task.objective,
                    "risk": observations[-1]["result"],
                },
            )
        if len(observations) == 3:
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.82,
                reason="Route the draft to the configured independent governance reviewer.",
                tool_id="emit-work-order",
                arguments={
                    "intake_artifact_ref": observations[-1]["result"]["artifact_ref"],
                    "owner_role_id": context.template.reviewer_role_id,
                },
            )
        if len(observations) == 4:
            intake = observations[2]["result"]
            work_order = observations[3]["result"]
            evidence_refs = (
                intake["artifact_ref"],
                work_order["work_order_ref"],
                *tuple(work_order.get("evidence_refs", ())),
            )
            return HarnessModelAction(
                action_type=HarnessActionType.COMPLETE,
                progress_score=1.0,
                reason="The intake package is ready for independent review, not final approval.",
                output={
                    "status": "submitted_for_independent_review",
                    "intake_artifact_ref": intake["artifact_ref"],
                    "work_order_ref": work_order["work_order_ref"],
                    "reviewer_role_id": context.template.reviewer_role_id,
                },
                evidence_refs=evidence_refs,
            )
        raise PolicyViolationError("development gateway received an unsupported observation state")

    @staticmethod
    def _decide_regulated_workstream(
        context: HarnessModelContext,
    ) -> HarnessModelAction:
        if context.template.generated_by != "regulated-agent-skill-factory-v1":
            raise PolicyViolationError(
                f"development gateway does not implement template: {context.template.id}"
            )
        try:
            raw_packet = json.loads(context.instance.assignment)
        except json.JSONDecodeError as error:
            raise PolicyViolationError(
                "regulated Agent requires a valid structured TaskPacket"
            ) from error
        try:
            packet = LifecycleWorkstreamTaskPacket.model_validate(raw_packet)
        except ValueError:
            try:
                optimization_packet = OptimizationCandidateTaskPacket.model_validate(
                    raw_packet
                )
            except ValueError as error:
                raise PolicyViolationError(
                    "regulated Agent requires a Lifecycle or Optimization TaskPacket"
                ) from error
            return DeterministicIntakeGateway._decide_optimization_candidate(
                context,
                optimization_packet,
            )
        if packet.assigned_role_id != context.template.role_id:
            raise PolicyViolationError(
                "Lifecycle TaskPacket role does not match the active Agent Template"
            )
        if context.instance.project_id != packet.project_id:
            raise PolicyViolationError(
                "Lifecycle TaskPacket project does not match the Agent instance"
            )
        observations = context.observations
        if not observations:
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.3,
                reason="Verify the locked governance baseline before role execution.",
                tool_id="read-governance-baseline",
            )
        if len(observations) == 1:
            governance_evidence = tuple(
                str(item) for item in observations[0].get("evidence_refs", ())
            )
            packet_ref = (
                f"lifecycle-task-packet://{packet.lifecycle_run_id}/"
                f"{packet.stage_code}/{packet.stage_revision}/{packet.workstream_id}/"
                f"attempt/{packet.execution_attempt}"
            )
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.75,
                reason=(
                    "Produce the assigned role deliverable and preserve it as a "
                    "candidate for independent gate review."
                ),
                tool_id="record-role-deliverable",
                arguments={
                    "role_id": packet.assigned_role_id,
                    "stage_code": packet.stage_code,
                    "deliverable_type": packet.workstream_name,
                    "summary": (
                        f"Completed {packet.workstream_name}: "
                        f"{packet.workstream_description}"
                    ),
                    "evidence_refs": (
                        packet_ref,
                        *governance_evidence,
                    ),
                },
            )
        if len(observations) == 2:
            result = observations[1].get("result")
            if not isinstance(result, dict):
                raise PolicyViolationError(
                    "regulated workstream deliverable result is missing"
                )
            artifact_ref = result.get("artifact_ref")
            deliverable = result.get("deliverable")
            if not isinstance(artifact_ref, str) or not isinstance(deliverable, dict):
                raise PolicyViolationError(
                    "regulated workstream deliverable is structurally invalid"
                )
            evidence_refs = tuple(
                dict.fromkeys(
                    (
                        artifact_ref,
                        *tuple(str(item) for item in result.get("evidence_refs", ())),
                        *tuple(
                            str(item) for item in observations[0].get("evidence_refs", ())
                        ),
                    )
                )
            )
            return HarnessModelAction(
                action_type=HarnessActionType.COMPLETE,
                progress_score=1.0,
                reason=(
                    "The role deliverable is evidence-linked and ready for independent "
                    "lifecycle gate review."
                ),
                output={
                    "status": "candidate_deliverable_recorded",
                    "lifecycle_run_id": packet.lifecycle_run_id,
                    "stage_code": packet.stage_code,
                    "stage_revision": packet.stage_revision,
                    "workstream_id": packet.workstream_id,
                    "role_id": packet.assigned_role_id,
                    "reviewer_role_id": packet.reviewer_role_id,
                    "artifact_ref": artifact_ref,
                    "artifact_sha256": result.get("artifact_sha256"),
                    "deliverable": deliverable,
                },
                evidence_refs=evidence_refs,
            )
        raise PolicyViolationError(
            "regulated workstream gateway received an unsupported observation state"
        )

    @staticmethod
    def _decide_optimization_candidate(
        context: HarnessModelContext,
        packet: OptimizationCandidateTaskPacket,
    ) -> HarnessModelAction:
        if packet.generator_role_id != context.template.role_id:
            raise PolicyViolationError(
                "Optimization TaskPacket generator role does not match the active template"
            )
        observations = context.observations
        if not observations:
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.3,
                reason="Verify the locked governance baseline before candidate generation.",
                tool_id="read-governance-baseline",
            )
        if len(observations) == 1:
            governance_evidence = tuple(
                str(item) for item in observations[0].get("evidence_refs", ())
            )
            packet_ref = f"optimization-task-packet://{packet.cluster_id}"
            return HarnessModelAction(
                action_type=HarnessActionType.TOOL_CALL,
                progress_score=0.75,
                reason=(
                    "Generate an evidence-linked improvement candidate without changing "
                    "production policy or its evaluation thresholds."
                ),
                tool_id="record-role-deliverable",
                arguments={
                    "role_id": packet.generator_role_id,
                    "stage_code": "14",
                    "deliverable_type": "optimization candidate draft",
                    "summary": (
                        f"Candidate {packet.suggested_candidate_version} for "
                        f"{packet.target_type.value}/{packet.target_id} addresses "
                        f"failure cluster {packet.failure_signature}."
                    ),
                    "evidence_refs": (
                        packet_ref,
                        *packet.failure_refs,
                        *governance_evidence,
                    ),
                },
            )
        if len(observations) == 2:
            result = observations[1].get("result")
            if not isinstance(result, dict):
                raise PolicyViolationError(
                    "optimization candidate deliverable result is missing"
                )
            artifact_ref = result.get("artifact_ref")
            deliverable = result.get("deliverable")
            if not isinstance(artifact_ref, str) or not isinstance(deliverable, dict):
                raise PolicyViolationError(
                    "optimization candidate deliverable is structurally invalid"
                )
            evidence_refs = tuple(
                dict.fromkeys(
                    (
                        artifact_ref,
                        *tuple(str(item) for item in result.get("evidence_refs", ())),
                        *tuple(
                            str(item) for item in observations[0].get("evidence_refs", ())
                        ),
                    )
                )
            )
            return HarnessModelAction(
                action_type=HarnessActionType.COMPLETE,
                progress_score=1.0,
                reason=(
                    "The optimization draft is versioned and ready for independent "
                    "evaluation, not production promotion."
                ),
                output={
                    "status": "optimization_candidate_draft_recorded",
                    "cluster_id": packet.cluster_id,
                    "target_type": packet.target_type,
                    "target_id": packet.target_id,
                    "base_version": packet.base_version,
                    "candidate_version": packet.suggested_candidate_version,
                    "baseline_artifact_ref": packet.baseline_artifact_ref,
                    "candidate_artifact_ref": artifact_ref,
                    "generator_role_id": packet.generator_role_id,
                    "reviewer_role_id": packet.reviewer_role_id,
                    "artifact_sha256": result.get("artifact_sha256"),
                    "deliverable": deliverable,
                },
                evidence_refs=evidence_refs,
            )
        raise PolicyViolationError(
            "optimization candidate gateway received an unsupported observation state"
        )
