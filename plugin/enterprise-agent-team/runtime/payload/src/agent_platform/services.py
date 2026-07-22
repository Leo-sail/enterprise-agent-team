from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

from .domain import (
    AgentInstance,
    AgentInstanceCreate,
    AgentTemplate,
    LifecycleDefinition,
    LifecycleStageDefinition,
    MemoryCandidateCreate,
    MemoryContentClass,
    MemoryConfirm,
    MemoryDisposition,
    MemoryEvent,
    MemoryFeedback,
    MemoryFeedbackOutcome,
    MemoryReflectionRequest,
    MemoryReflectionRun,
    MemoryReflectionStatus,
    MemoryRecord,
    MemoryScope,
    MemoryRetentionSweep,
    MemorySearchResult,
    MemoryStatus,
    MemorySupersede,
    MemoryType,
    MemorySourceClass,
    MemoryUtilityMetrics,
    ModelProfile,
    ModelRoutingEvent,
    ModelRoutingPolicy,
    ModelRoutingUpdate,
    RoleDefinition,
    RegistryCoverage,
    Task,
    TaskCreate,
    TaskEvent,
    TaskTransition,
    WorkflowCompositionCatalog,
    WorkflowRecommendation,
    WorkflowRecommendationRequest,
    new_id,
    utc_now,
)
from .errors import PolicyViolationError
from .security import assert_no_sensitive_data
from .state_machine import TaskStateMachine
from .store import InMemoryStore
from .model_routing import ModelRoutingService
from .project_isolation import assert_project_access, assert_same_project
from .projects import ProjectService
from .workflow_composition import WorkflowCompositionService


class TaskService:
    def __init__(
        self,
        store: InMemoryStore,
        routing: ModelRoutingService,
        workflows: WorkflowCompositionService,
        projects: ProjectService,
    ) -> None:
        self._store = store
        self._routing = routing
        self._workflows = workflows
        self._projects = projects

    def create(
        self,
        tenant_id: str,
        request: TaskCreate,
        actor_id: str,
        *,
        execution_key: str | None = None,
    ) -> Task:
        project_id = assert_project_access(request.project_id)
        self._projects.get(tenant_id, project_id)
        self._store.get_role(request.requested_role_id)
        if execution_key is not None:
            existing = self._store.find_task_by_execution_key(tenant_id, execution_key)
            if existing is not None:
                if (
                    existing.objective != request.objective
                    or existing.project_id != project_id
                    or existing.requested_role_id != request.requested_role_id
                    or existing.workflow_request != request.workflow
                ):
                    raise PolicyViolationError(
                        "task execution key was reused for a different command"
                    )
                return existing
        routing = self._routing.route(tenant_id, request.objective)
        recommendation = self._workflows.recommend_internal(
            request.workflow, routing.intent
        ) or self._workflows.recommend(
            WorkflowRecommendationRequest(
                objective=request.objective,
                preferred_composition_id=(
                    None
                    if request.workflow in {"auto", "regulated_intake_v1"}
                    else request.workflow
                ),
                autonomy_level=request.autonomy_level,
                requested_role_id=request.requested_role_id,
            ),
            routing.intent,
        )
        selected_workflow = (
            request.workflow
            if recommendation.selection_mode == "internal"
            else recommendation.composition.id
        )
        task = Task(
            id=(
                f"task_{hashlib.sha256(f'{project_id}:{execution_key}'.encode('utf-8')).hexdigest()[:32]}"
                if execution_key is not None
                else new_id("task")
            ),
            tenant_id=tenant_id,
            project_id=project_id,
            execution_key=execution_key,
            objective=request.objective,
            workflow=selected_workflow,
            workflow_request=request.workflow,
            workflow_composition_id=recommendation.composition.id,
            workflow_composition_version=recommendation.composition.version,
            workflow_component_ids=tuple(
                component.id for component in recommendation.composition.components
            ),
            workflow_catalog_sha256=recommendation.catalog_sha256,
            workflow_selection_mode=recommendation.selection_mode,
            workflow_selection_reasons=recommendation.selection_reasons,
            autonomy_level=request.autonomy_level,
            requested_role_id=request.requested_role_id,
            budget=request.budget,
            intent_type=routing.intent.intent_type,
            intent_confidence=routing.intent.confidence,
            intent_signals=routing.intent.signals,
            routed_model_id=routing.selected_model_id,
            routing_policy_version=routing.policy_version,
            routing_reason=routing.reason,
        )
        created, _ = self._store.create_task_with_event(
            task,
            event_type="task.created",
            actor_id=actor_id,
            payload={
                "workflow": task.workflow,
                "project_id": task.project_id,
                "workflow_request": task.workflow_request,
                "workflow_composition_id": task.workflow_composition_id,
                "workflow_composition_version": task.workflow_composition_version,
                "workflow_component_ids": task.workflow_component_ids,
                "workflow_catalog_sha256": task.workflow_catalog_sha256,
                "workflow_selection_mode": task.workflow_selection_mode,
                "workflow_selection_reasons": task.workflow_selection_reasons,
                "autonomy_level": task.autonomy_level,
                "requested_role_id": task.requested_role_id,
                "intent_type": routing.intent.intent_type,
                "intent_confidence": routing.intent.confidence,
                "intent_signals": routing.intent.signals,
                "selected_model_id": routing.selected_model_id,
                "selection_mode": routing.selection_mode,
                "routing_policy_version": routing.policy_version,
                "routing_reason": routing.reason,
                "execution_key": execution_key,
            },
        )
        return created

    def get(self, tenant_id: str, task_id: str) -> Task:
        return self._store.get_task(tenant_id, task_id)

    def events(self, tenant_id: str, task_id: str) -> tuple[TaskEvent, ...]:
        return self._store.list_task_events(tenant_id, task_id)

    def transition(self, tenant_id: str, task_id: str, request: TaskTransition) -> Task:
        current = self._store.get_task(tenant_id, task_id)
        TaskStateMachine.ensure_allowed(current.status, request.target_status)
        now = utc_now()
        updated = current.model_copy(
            update={
                "status": request.target_status,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_task_with_event(
            updated,
            expected_version=current.version,
            event_type="task.status_changed",
            actor_id=request.actor_id,
            payload={
                "from": current.status,
                "to": request.target_status,
                "reason": request.reason,
            },
        )
        return saved


class RegistryService:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def roles(self) -> tuple[RoleDefinition, ...]:
        return self._store.list_roles()

    def templates(self) -> tuple[AgentTemplate, ...]:
        return self._store.list_templates()

    def lifecycle(self) -> LifecycleDefinition:
        return self._store.get_lifecycle_definition()

    def lifecycle_stages(self) -> tuple[LifecycleStageDefinition, ...]:
        return self._store.list_lifecycle_stages()

    def lifecycle_stage(self, code: str) -> LifecycleStageDefinition:
        return self._store.get_lifecycle_stage(code)

    def coverage(self) -> RegistryCoverage:
        roles = self._store.list_roles()
        templates = self._store.list_templates()
        template_ids = {template.id for template in templates}
        skill_ids = set(self._store.list_agent_skill_ids())
        responsibility_roles = tuple(
            role for role in roles if role.catalog_kind == "responsibility"
        )
        system_roles = tuple(role for role in roles if role.catalog_kind == "system")
        missing_templates = tuple(
            role.id
            for role in responsibility_roles
            if role.agent_template_id not in template_ids
        )
        missing_skills = tuple(
            role.id
            for role in responsibility_roles
            if set(role.skill_ids) - skill_ids
        )
        defense_counts: dict[str, int] = {}
        for role in responsibility_roles:
            key = role.defense_line.value
            defense_counts[key] = defense_counts.get(key, 0) + 1
        lifecycle = self._store.get_lifecycle_definition()
        return RegistryCoverage(
            responsibility_role_count=len(responsibility_roles),
            system_role_count=len(system_roles),
            defense_line_counts=defense_counts,
            lifecycle_stage_count=len(lifecycle.stages),
            agent_template_count=len(templates),
            responsibility_template_coverage=(
                len(responsibility_roles) - len(missing_templates)
            ),
            agent_skill_count=len(skill_ids),
            missing_role_template_ids=missing_templates,
            missing_role_skill_ids=missing_skills,
            source_sha256=lifecycle.source_sha256,
        )

    def create_instance(
        self,
        tenant_id: str,
        request: AgentInstanceCreate,
        *,
        instance_id: str | None = None,
    ) -> AgentInstance:
        template = self._store.get_template(request.template_id)
        if not template.active:
            raise PolicyViolationError(f"agent template is inactive: {template.id}")
        instance = AgentInstance(
            id=instance_id or new_id("agent"),
            tenant_id=tenant_id,
            template_id=template.id,
            role_id=template.role_id,
            project_id=request.project_id,
            assignment=request.assignment,
        )
        return self._store.add_instance(instance)


class ModelRoutingFacade:
    def __init__(self, routing: ModelRoutingService) -> None:
        self._routing = routing

    def models(self) -> tuple[ModelProfile, ...]:
        return self._routing.models()

    def policy(self, tenant_id: str) -> ModelRoutingPolicy:
        return self._routing.policy(tenant_id)

    def update(
        self, tenant_id: str, request: ModelRoutingUpdate, actor_id: str
    ) -> ModelRoutingPolicy:
        return self._routing.update_policy(tenant_id, request, actor_id)

    def events(self, tenant_id: str) -> tuple[ModelRoutingEvent, ...]:
        return self._routing.events(tenant_id)


class WorkflowCompositionFacade:
    def __init__(
        self,
        workflows: WorkflowCompositionService,
        routing: ModelRoutingService,
    ) -> None:
        self._workflows = workflows
        self._routing = routing

    def catalog(self) -> WorkflowCompositionCatalog:
        return self._workflows.catalog()

    def recommend(
        self,
        tenant_id: str,
        request: WorkflowRecommendationRequest,
    ) -> WorkflowRecommendation:
        routing = self._routing.route(tenant_id, request.objective)
        return self._workflows.recommend(request, routing.intent)


class MemoryService:
    _ALLOWED_SCOPES = {
        MemoryContentClass.USER_PROFILE: {MemoryScope.USER_PREFERENCE},
        MemoryContentClass.DEVELOPMENT_PREFERENCE: {MemoryScope.USER_PREFERENCE},
        MemoryContentClass.USER_CAPABILITY: {MemoryScope.USER_PREFERENCE},
        MemoryContentClass.SYSTEM_RULE: {
            MemoryScope.ORGANIZATION,
            MemoryScope.REGULATORY_CONTROL,
            MemoryScope.INDEPENDENT_ASSURANCE,
        },
        MemoryContentClass.DEIDENTIFIED_PROJECT_RETROSPECTIVE: {
            MemoryScope.ORGANIZATION,
        },
    }
    _ALLOWED_TYPES = {
        MemoryContentClass.USER_PROFILE: {MemoryType.SEMANTIC},
        MemoryContentClass.DEVELOPMENT_PREFERENCE: {MemoryType.PREFERENCE},
        MemoryContentClass.USER_CAPABILITY: {MemoryType.CAPABILITY},
        MemoryContentClass.SYSTEM_RULE: {MemoryType.GOVERNANCE, MemoryType.PROCEDURAL},
        MemoryContentClass.DEIDENTIFIED_PROJECT_RETROSPECTIVE: {
            MemoryType.PERFORMANCE,
            MemoryType.NEGATIVE,
            MemoryType.PROCEDURAL,
        },
    }
    _PROJECT_DETAIL_MARKERS = (
        "/users/",
        "file:///",
        "task_",
        "graph_",
        "run_",
        "bundle_",
        "release_",
        "project-",
        "project_",
        "```",
        "api_key",
        "api key",
        "password",
        "secret",
        "credential",
    )

    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def propose(self, tenant_id: str, request: MemoryCandidateCreate) -> MemoryRecord:
        assert_no_sensitive_data(request.statement)
        self._validate_memory_boundary(request)
        now = utc_now()
        if request.expires_at is not None and request.expires_at <= now:
            raise PolicyViolationError("memory candidate expiry must be in the future")
        content_sha256 = self._content_sha256(
            request.scope.value,
            request.scope_id,
            request.content_class.value,
            request.memory_type.value,
            request.statement,
        )
        for existing in self._store.list_memories(tenant_id):
            if (
                existing.content_hash == content_sha256
                and existing.status != MemoryStatus.TOMBSTONED
            ):
                updated = existing.model_copy(
                    update={
                        "source_refs": tuple(
                            dict.fromkeys((*existing.source_refs, *request.source_refs))
                        ),
                        "evidence_refs": tuple(
                            dict.fromkeys((*existing.evidence_refs, *request.evidence_refs))
                        ),
                        "confidence": max(existing.confidence, request.confidence),
                        "observation_count": existing.observation_count + 1,
                        "last_observed_at": now,
                        "version": existing.version + 1,
                    }
                )
                saved, _ = self._store.save_memory_with_event(
                    updated,
                    expected_version=existing.version,
                    event_type="memory.observed_again",
                    actor_id=request.writer_agent_id,
                    payload={"content_sha256": content_sha256},
                )
                return saved
        contradictions = tuple(
            item.id
            for item in self._store.list_memories(tenant_id)
            if item.scope == request.scope
            and item.scope_id == request.scope_id
            and item.content_class == request.content_class
            and item.memory_type == request.memory_type
            and item.status in {MemoryStatus.CONFIRMED, MemoryStatus.DISPUTED}
            and self._contradicts(item.statement, request.statement)
        )
        memory = MemoryRecord(
            id=new_id("mem"),
            tenant_id=tenant_id,
            scope=request.scope,
            scope_id=request.scope_id,
            content_class=request.content_class,
            memory_type=request.memory_type,
            statement=request.statement,
            source_class=request.source_class,
            source_refs=request.source_refs,
            evidence_refs=request.evidence_refs,
            confidence=request.confidence,
            expires_at=request.expires_at or now + timedelta(days=365),
            sensitivity=request.sensitivity,
            content_hash=content_sha256,
            contradiction_refs=contradictions,
            status=(
                MemoryStatus.UNDER_REVIEW
                if contradictions
                else MemoryStatus.PROPOSED
            ),
            writer_agent_id=request.writer_agent_id,
            created_at=now,
            last_observed_at=now,
        )
        saved, _ = self._store.add_memory_with_event(
            memory,
            event_type=(
                "memory.conflict_detected" if contradictions else "memory.proposed"
            ),
            actor_id=request.writer_agent_id,
            payload={
                "content_sha256": content_sha256,
                "contradiction_refs": contradictions,
            },
        )
        return saved

    def confirm(self, tenant_id: str, memory_id: str, request: MemoryConfirm) -> MemoryRecord:
        current = self._store.get_memory(tenant_id, memory_id)
        if current.status not in {MemoryStatus.PROPOSED, MemoryStatus.UNDER_REVIEW}:
            raise PolicyViolationError(f"memory cannot be confirmed from status: {current.status}")
        if request.reviewer_id == current.writer_agent_id:
            raise PolicyViolationError("memory writer cannot independently confirm its own candidate")
        if current.contradiction_refs:
            raise PolicyViolationError(
                "conflicting memory cannot be confirmed; dispute or supersede it"
            )
        now = utc_now()
        updated = current.model_copy(
            update={
                "status": MemoryStatus.CONFIRMED,
                "reviewer_id": request.reviewer_id,
                "last_confirmed_at": now,
                "version": current.version + 1,
            }
        )
        saved, _ = self._store.save_memory_with_event(
            updated,
            expected_version=current.version,
            event_type="memory.confirmed",
            actor_id=request.reviewer_id,
            payload={"reviewer_id": request.reviewer_id},
        )
        return saved

    def get(self, tenant_id: str, memory_id: str) -> MemoryRecord:
        return self._store.get_memory(tenant_id, memory_id)

    def events(self, tenant_id: str, memory_id: str) -> tuple[MemoryEvent, ...]:
        return self._store.list_memory_events(tenant_id, memory_id)

    def dispute(
        self,
        tenant_id: str,
        memory_id: str,
        request: MemoryDisposition,
        actor_id: str,
    ) -> MemoryRecord:
        current = self.get(tenant_id, memory_id)
        self._require_version(current, request.expected_version)
        if current.status in {MemoryStatus.TOMBSTONED, MemoryStatus.SUPERSEDED}:
            raise PolicyViolationError(f"memory cannot be disputed from {current.status}")
        updated = current.model_copy(
            update={
                "status": MemoryStatus.DISPUTED,
                "version": current.version + 1,
            }
        )
        saved, _ = self._store.save_memory_with_event(
            updated,
            expected_version=current.version,
            event_type="memory.disputed",
            actor_id=actor_id,
            payload={"reason": request.reason, "evidence_refs": request.evidence_refs},
        )
        return saved

    def supersede(
        self,
        tenant_id: str,
        candidate_id: str,
        request: MemorySupersede,
    ) -> MemoryRecord:
        candidate = self.get(tenant_id, candidate_id)
        prior = self.get(tenant_id, request.prior_memory_id)
        self._require_version(candidate, request.expected_candidate_version)
        self._require_version(prior, request.expected_prior_version)
        if request.reviewer_id == candidate.writer_agent_id:
            raise PolicyViolationError("memory writer cannot approve its own supersession")
        if candidate.scope != prior.scope or candidate.scope_id != prior.scope_id:
            raise PolicyViolationError("superseding memories must share the same scope")
        if candidate.memory_type != prior.memory_type:
            raise PolicyViolationError("superseding memories must share the same type")
        if candidate.content_class != prior.content_class:
            raise PolicyViolationError("superseding memories must share the same content class")
        if candidate.status not in {
            MemoryStatus.PROPOSED,
            MemoryStatus.UNDER_REVIEW,
            MemoryStatus.DISPUTED,
        }:
            raise PolicyViolationError(
                f"candidate cannot supersede from {candidate.status}"
            )
        if prior.status not in {MemoryStatus.CONFIRMED, MemoryStatus.DISPUTED}:
            raise PolicyViolationError(f"prior memory cannot be superseded from {prior.status}")
        now = utc_now()
        confirmed = candidate.model_copy(
            update={
                "status": MemoryStatus.CONFIRMED,
                "supersedes": prior.id,
                "contradiction_refs": tuple(
                    item for item in candidate.contradiction_refs if item != prior.id
                ),
                "reviewer_id": request.reviewer_id,
                "last_confirmed_at": now,
                "evidence_refs": tuple(
                    dict.fromkeys((*candidate.evidence_refs, *request.evidence_refs))
                ),
                "version": candidate.version + 1,
            }
        )
        superseded = prior.model_copy(
            update={
                "status": MemoryStatus.SUPERSEDED,
                "superseded_by": candidate.id,
                "version": prior.version + 1,
            }
        )
        saved, _, _ = self._store.supersede_memories(
            confirmed,
            superseded,
            expected_candidate_version=candidate.version,
            expected_prior_version=prior.version,
            actor_id=request.reviewer_id,
            payload={
                "prior_memory_id": prior.id,
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
            },
        )
        return saved

    def tombstone(
        self,
        tenant_id: str,
        memory_id: str,
        request: MemoryDisposition,
        actor_id: str,
    ) -> MemoryRecord:
        current = self.get(tenant_id, memory_id)
        self._require_version(current, request.expected_version)
        if current.legal_hold:
            raise PolicyViolationError("memory is under legal hold and cannot be tombstoned")
        if current.status == MemoryStatus.TOMBSTONED:
            return current
        now = utc_now()
        updated = current.model_copy(
            update={
                "statement": "[tombstoned]",
                "source_refs": tuple(),
                "evidence_refs": tuple(request.evidence_refs),
                "status": MemoryStatus.TOMBSTONED,
                "tombstone_reason": request.reason,
                "deleted_at": now,
                "version": current.version + 1,
            }
        )
        saved, _ = self._store.save_memory_with_event(
            updated,
            expected_version=current.version,
            event_type="memory.tombstoned",
            actor_id=actor_id,
            payload={
                "reason": request.reason,
                "deletion_evidence_refs": request.evidence_refs,
                "prior_content_sha256": current.content_hash,
            },
        )
        return saved

    def feedback(
        self,
        tenant_id: str,
        memory_id: str,
        request: MemoryFeedback,
        actor_id: str,
    ) -> MemoryRecord:
        current = self.get(tenant_id, memory_id)
        self._require_version(current, request.expected_version)
        if current.status not in {MemoryStatus.CONFIRMED, MemoryStatus.DISPUTED}:
            raise PolicyViolationError(f"memory feedback is invalid for {current.status}")
        counters = {
            MemoryFeedbackOutcome.ACCEPTED: "accepted_count",
            MemoryFeedbackOutcome.REJECTED: "rejected_count",
            MemoryFeedbackOutcome.HARMFUL: "harmful_count",
        }
        field_name = counters[request.outcome]
        updated = current.model_copy(
            update={
                field_name: getattr(current, field_name) + 1,
                "status": (
                    MemoryStatus.DISPUTED
                    if request.outcome == MemoryFeedbackOutcome.HARMFUL
                    else current.status
                ),
                "version": current.version + 1,
            }
        )
        saved, _ = self._store.save_memory_with_event(
            updated,
            expected_version=current.version,
            event_type=f"memory.feedback_{request.outcome.value}",
            actor_id=actor_id,
            payload={
                "task_ref_sha256": hashlib.sha256(
                    request.task_id.encode("utf-8")
                ).hexdigest(),
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
            },
        )
        return saved

    def retention_sweep(
        self,
        tenant_id: str,
        request: MemoryRetentionSweep,
        actor_id: str,
    ) -> tuple[MemoryRecord, ...]:
        now = utc_now()
        changed: list[MemoryRecord] = []
        for current in self._store.list_memories(tenant_id):
            if current.status not in {MemoryStatus.CONFIRMED, MemoryStatus.DISPUTED}:
                continue
            expired = current.expires_at is not None and current.expires_at <= now
            confidence = max(0.0, current.confidence - request.confidence_decay)
            stale = expired or confidence < request.stale_threshold
            if not stale and confidence == current.confidence:
                continue
            updated = current.model_copy(
                update={
                    "status": MemoryStatus.STALE if stale else current.status,
                    "confidence": confidence,
                    "version": current.version + 1,
                }
            )
            saved, _ = self._store.save_memory_with_event(
                updated,
                expected_version=current.version,
                event_type=("memory.expired" if expired else "memory.confidence_decayed"),
                actor_id=actor_id,
                payload={
                    "prior_confidence": current.confidence,
                    "new_confidence": confidence,
                    "stale": stale,
                },
            )
            changed.append(saved)
        return tuple(changed)

    def reflect(
        self,
        tenant_id: str,
        request: MemoryReflectionRequest,
        actor_id: str,
    ) -> MemoryReflectionRun:
        assert_project_access(request.project_id)
        if request.scope != MemoryScope.ORGANIZATION:
            raise PolicyViolationError(
                "project reflection may write only deidentified organization retrospectives"
            )
        sources = self._reflection_sources(tenant_id, request.project_id)
        sources = sources[: request.max_sources]
        falsification = self._falsification_target(tenant_id, request)
        candidate_ids: list[str] = []
        for created_at, source_ref, event_type in sources:
            negative = any(
                marker in event_type
                for marker in ("failed", "rejected", "stopped", "rolled_back")
            )
            statement = self._retrospective_statement(event_type, negative)
            candidate = self.propose(
                tenant_id,
                MemoryCandidateCreate(
                    scope=request.scope,
                    scope_id=request.scope_id,
                    content_class=MemoryContentClass.DEIDENTIFIED_PROJECT_RETROSPECTIVE,
                    memory_type=(MemoryType.NEGATIVE if negative else MemoryType.PERFORMANCE),
                    statement=statement,
                    source_class=MemorySourceClass.SYSTEM_RECORD,
                    source_refs=(source_ref,),
                    evidence_refs=(source_ref,),
                    confidence=0.9 if not negative else 0.85,
                    expires_at=created_at + timedelta(days=180),
                    writer_agent_id=actor_id,
                ),
            )
            candidate_ids.append(candidate.id)
        last = sources[-1] if sources else None
        reflection = MemoryReflectionRun(
            id=new_id("memoryreflection"),
            tenant_id=tenant_id,
            scope=request.scope,
            scope_id=request.scope_id,
            status=(MemoryReflectionStatus.DATA if sources else MemoryReflectionStatus.EMPTY),
            source_refs=tuple(item[1] for item in sources),
            candidate_ids=tuple(dict.fromkeys(candidate_ids)),
            falsification_memory_id=falsification.id if falsification else None,
            cursor_created_at=(last[0] if last else None),
            cursor_ref=(last[1] if last else None),
            requested_by=actor_id,
        )
        return self._store.add_memory_reflection(reflection)

    def reflections(self, tenant_id: str) -> tuple[MemoryReflectionRun, ...]:
        return self._store.list_memory_reflections(tenant_id)

    def metrics(self, tenant_id: str) -> MemoryUtilityMetrics:
        memories = self._store.list_memories(tenant_id)
        retrievals = sum(item.retrieval_count for item in memories)
        accepted = sum(item.accepted_count for item in memories)
        rejected = sum(item.rejected_count for item in memories)
        harmful = sum(item.harmful_count for item in memories)
        feedback_total = accepted + rejected + harmful
        return MemoryUtilityMetrics(
            confirmed_count=sum(item.status == MemoryStatus.CONFIRMED for item in memories),
            disputed_count=sum(item.status == MemoryStatus.DISPUTED for item in memories),
            stale_count=sum(item.status == MemoryStatus.STALE for item in memories),
            tombstoned_count=sum(item.status == MemoryStatus.TOMBSTONED for item in memories),
            retrieval_count=retrievals,
            accepted_count=accepted,
            rejected_count=rejected,
            harmful_count=harmful,
            retrieval_precision=(accepted / feedback_total if feedback_total else 0.0),
            harmful_rate=(harmful / feedback_total if feedback_total else 0.0),
            pending_conflict_count=sum(
                bool(item.contradiction_refs)
                and item.status in {MemoryStatus.PROPOSED, MemoryStatus.UNDER_REVIEW}
                for item in memories
            ),
        )

    def search(
        self,
        tenant_id: str,
        *,
        scope_id: str | None = None,
        query: str | None = None,
        actor_id: str = "memory-reader",
        now: datetime | None = None,
    ) -> MemorySearchResult:
        current_time = now or utc_now()
        normalized_query = query.casefold() if query else None
        matches = []
        for memory in self._store.list_memories(tenant_id):
            if memory.status != MemoryStatus.CONFIRMED:
                continue
            if memory.expires_at is not None and memory.expires_at <= current_time:
                continue
            if scope_id is not None and memory.scope_id != scope_id:
                continue
            if normalized_query and normalized_query not in memory.statement.casefold():
                continue
            matches.append(memory)
        matches.sort(key=lambda item: (item.confidence, item.last_observed_at), reverse=True)
        audited: list[MemoryRecord] = []
        for current in matches:
            updated = current.model_copy(
                update={
                    "retrieval_count": current.retrieval_count + 1,
                    "last_retrieved_at": current_time,
                    "version": current.version + 1,
                }
            )
            saved, _ = self._store.save_memory_with_event(
                updated,
                expected_version=current.version,
                event_type="memory.retrieved",
                actor_id=actor_id,
                payload={
                    "scope_id": scope_id,
                    "query_sha256": hashlib.sha256(
                        (query or "").encode("utf-8")
                    ).hexdigest(),
                    "memory_is_untrusted_data": True,
                },
            )
            audited.append(saved)
        return MemorySearchResult(items=tuple(audited), count=len(audited))

    def _reflection_sources(
        self, tenant_id: str, project_id: str
    ) -> tuple[tuple[datetime, str, str], ...]:
        items: list[tuple[datetime, str, str]] = []
        for task in self._store.list_tasks(tenant_id):
            if task.project_id != project_id:
                continue
            for event in self._store.list_task_events(tenant_id, task.id):
                if any(marker in event.event_type for marker in ("completed", "failed", "rejected")):
                    items.append(
                        (event.created_at, self._deidentified_ref("task", task.id, event.sequence), event.event_type)
                    )
        for run in self._store.list_harness_runs(tenant_id):
            if run.project_id != project_id:
                continue
            for event in self._store.list_harness_events(tenant_id, run.id):
                if event.event_type in {"run.completed", "run.failed", "run.stopped"}:
                    items.append(
                        (event.created_at, self._deidentified_ref("harness", run.id, event.sequence), event.event_type)
                    )
        for run in self._store.list_graph_runs(tenant_id):
            if run.project_id != project_id:
                continue
            for event in self._store.list_graph_events(tenant_id, run.id):
                if event.event_type in {"graph.completed", "graph.failed", "approval.rejected"}:
                    items.append(
                        (event.created_at, self._deidentified_ref("graph", run.id, event.sequence), event.event_type)
                    )
        for release in self._store.list_releases(tenant_id):
            if release.project_id != project_id:
                continue
            for event in self._store.list_release_events(tenant_id, release.id):
                if event.event_type in {
                    "release.canary_promoted",
                    "release.health_healthy",
                    "release.canary_failed",
                    "release.rolled_back",
                }:
                    items.append(
                        (event.created_at, self._deidentified_ref("release", release.id, event.sequence), event.event_type)
                    )
        items.sort(key=lambda item: (item[0], item[1]))
        return tuple(items)

    def _falsification_target(
        self, tenant_id: str, request: MemoryReflectionRequest
    ) -> MemoryRecord | None:
        candidates = [
            item
            for item in self._store.list_memories(tenant_id)
            if item.status == MemoryStatus.CONFIRMED
            and item.scope == request.scope
            and item.scope_id == request.scope_id
            and item.content_class == MemoryContentClass.DEIDENTIFIED_PROJECT_RETROSPECTIVE
        ]
        return min(
            candidates,
            key=lambda item: (item.confidence, item.last_confirmed_at or item.created_at),
            default=None,
        )

    @staticmethod
    def _content_sha256(
        scope: str,
        scope_id: str,
        content_class: str,
        memory_type: str,
        statement: str,
    ) -> str:
        normalized = " ".join(statement.casefold().split())
        return hashlib.sha256(
            f"{scope}\0{scope_id}\0{content_class}\0{memory_type}\0{normalized}".encode("utf-8")
        ).hexdigest()

    @classmethod
    def _validate_memory_boundary(cls, request: MemoryCandidateCreate) -> None:
        if request.scope not in cls._ALLOWED_SCOPES[request.content_class]:
            raise PolicyViolationError("memory scope is forbidden for this content class")
        if request.memory_type not in cls._ALLOWED_TYPES[request.content_class]:
            raise PolicyViolationError("memory type is forbidden for this content class")
        values = (request.statement, *request.source_refs, *request.evidence_refs)
        normalized = "\n".join(values).casefold()
        if "\\" in normalized or any(marker in normalized for marker in cls._PROJECT_DETAIL_MARKERS):
            raise PolicyViolationError(
                "long-term memory cannot contain project identifiers, paths, code or credentials"
            )
        if request.content_class == MemoryContentClass.DEIDENTIFIED_PROJECT_RETROSPECTIVE:
            allowed_prefix = "deidentified-evidence://sha256:"
            if any(not item.startswith(allowed_prefix) for item in (*request.source_refs, *request.evidence_refs)):
                raise PolicyViolationError(
                    "project retrospective evidence must use deidentified hashed references"
                )

    @staticmethod
    def _deidentified_ref(source_type: str, source_id: str, sequence: int) -> str:
        digest = hashlib.sha256(
            f"{source_type}\0{source_id}\0{sequence}".encode("utf-8")
        ).hexdigest()
        return f"deidentified-evidence://sha256:{digest}"

    @staticmethod
    def _retrospective_statement(event_type: str, negative: bool) -> str:
        if negative:
            return (
                "A controlled delivery outcome did not pass its acceptance boundary. "
                "Improve the relevant precondition check, preserve independent review, and "
                "require new evidence before repeating the action."
            )
        if "health" in event_type or "canary" in event_type:
            return (
                "Consecutive health evidence and reversible promotion controls improved delivery "
                "confidence; preserve both controls in future software work."
            )
        return (
            "A controlled delivery outcome passed with traceable evidence. Preserve explicit "
            "acceptance criteria, independent review, and evidence-linked completion."
        )

    @staticmethod
    def _contradicts(left: str, right: str) -> bool:
        def canonical(value: str) -> str:
            result = f" {' '.join(value.casefold().split())} "
            for marker in (
                " must not ",
                " does not ",
                " disabled ",
                " forbidden ",
                " must ",
                " enabled ",
                " allowed ",
            ):
                result = result.replace(marker, " ")
            return " ".join(result.split())

        left_negative = any(
            marker in f" {left.casefold()} "
            for marker in (" must not ", " does not ", " disabled ", " forbidden ")
        )
        right_negative = any(
            marker in f" {right.casefold()} "
            for marker in (" must not ", " does not ", " disabled ", " forbidden ")
        )
        return left_negative != right_negative and canonical(left) == canonical(right)

    @staticmethod
    def _require_version(memory: MemoryRecord, expected_version: int) -> None:
        if memory.version != expected_version:
            raise PolicyViolationError(
                f"memory version changed: expected {expected_version}, actual {memory.version}"
            )
