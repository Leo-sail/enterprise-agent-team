from __future__ import annotations

from collections import defaultdict
from threading import RLock
from typing import Any

from .domain import (
    AgentInstance,
    AgentTemplate,
    ArtifactBundle,
    FinalAcceptanceDossier,
    FinalAcceptanceEvent,
    FinalDistributionBundle,
    HarnessCheckpoint,
    HarnessRun,
    HarnessRunEvent,
    IdentityAuditEvent,
    IdentitySession,
    GraphCheckpoint,
    GraphEvent,
    GraphNodeExecution,
    GraphRun,
    LifecycleDefinition,
    LifecycleEvent,
    LifecycleGateSignature,
    LifecycleRun,
    LifecycleStageDefinition,
    MemoryRecord,
    MemoryEvent,
    MemoryReflectionRun,
    ModelInvocation,
    ModelInvocationEvent,
    ModelInvocationStatus,
    ModelProfile,
    ModelRoutingEvent,
    ModelRoutingPolicy,
    OptimizationCandidate,
    OptimizationCandidateEvent,
    OptimizationDeployment,
    OptimizationDeploymentEvent,
    OptimizationEvaluation,
    OptimizationFailureObservation,
    OptimizationTargetType,
    ReleaseEvent,
    ReleaseRun,
    ReleaseTargetState,
    RoleDefinition,
    SandboxRun,
    SandboxRunEvent,
    Task,
    TaskEvent,
    ToolExecutionRecord,
    ToolExecutionLedgerEntry,
    ToolExecutionStatus,
    ToolReconciliationDecision,
    ToolReconciliationEvent,
    new_id,
)
from .errors import ConflictError, NotFoundError
from .project_isolation import active_project_id, assert_project_access, assert_same_project


class InMemoryStore:
    """Thread-safe development store. Production will replace this with PostgreSQL."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._artifact_bundles: dict[str, ArtifactBundle] = {}
        self._sandbox_runs: dict[str, SandboxRun] = {}
        self._sandbox_events: dict[str, list[SandboxRunEvent]] = defaultdict(list)
        self._identity_sessions: dict[str, IdentitySession] = {}
        self._identity_events: dict[str, list[IdentityAuditEvent]] = defaultdict(list)
        self._tasks: dict[str, Task] = {}
        self._task_events: dict[str, list[TaskEvent]] = defaultdict(list)
        self._roles: dict[str, RoleDefinition] = {}
        self._lifecycle_stages: dict[str, LifecycleStageDefinition] = {}
        self._lifecycle_definition: LifecycleDefinition | None = None
        self._lifecycle_runs: dict[str, LifecycleRun] = {}
        self._lifecycle_signatures: dict[str, LifecycleGateSignature] = {}
        self._lifecycle_events: dict[str, list[LifecycleEvent]] = defaultdict(list)
        self._agent_skill_ids: set[str] = set()
        self._templates: dict[str, AgentTemplate] = {}
        self._instances: dict[str, AgentInstance] = {}
        self._memories: dict[str, MemoryRecord] = {}
        self._memory_events: dict[str, list[MemoryEvent]] = defaultdict(list)
        self._memory_reflections: dict[str, MemoryReflectionRun] = {}
        self._harness_runs: dict[str, HarnessRun] = {}
        self._harness_events: dict[str, list[HarnessRunEvent]] = defaultdict(list)
        self._checkpoints: dict[str, list[HarnessCheckpoint]] = defaultdict(list)
        self._tool_executions: dict[str, list[ToolExecutionRecord]] = defaultdict(list)
        self._tool_execution_ledger: dict[tuple[str, str], ToolExecutionLedgerEntry] = {}
        self._tool_reconciliation_events: dict[
            str, list[ToolReconciliationEvent]
        ] = defaultdict(list)
        self._model_profiles: dict[str, ModelProfile] = {}
        self._model_invocations: dict[str, ModelInvocation] = {}
        self._model_invocation_events: dict[
            str, list[ModelInvocationEvent]
        ] = defaultdict(list)
        self._routing_policies: dict[str, ModelRoutingPolicy] = {}
        self._routing_events: dict[str, list[ModelRoutingEvent]] = defaultdict(list)
        self._graph_runs: dict[str, GraphRun] = {}
        self._graph_events: dict[str, list[GraphEvent]] = defaultdict(list)
        self._graph_checkpoints: dict[str, list[GraphCheckpoint]] = defaultdict(list)
        self._graph_node_executions: dict[str, list[GraphNodeExecution]] = defaultdict(list)
        self._optimization_candidates: dict[str, OptimizationCandidate] = {}
        self._optimization_candidate_events: dict[
            str, list[OptimizationCandidateEvent]
        ] = defaultdict(list)
        self._optimization_evaluations: dict[str, OptimizationEvaluation] = {}
        self._optimization_deployments: dict[str, OptimizationDeployment] = {}
        self._optimization_deployment_events: dict[
            str, list[OptimizationDeploymentEvent]
        ] = defaultdict(list)
        self._optimization_failure_observations: dict[
            str, OptimizationFailureObservation
        ] = {}
        self._release_runs: dict[str, ReleaseRun] = {}
        self._release_targets: dict[str, ReleaseTargetState] = {}
        self._release_events: dict[str, list[ReleaseEvent]] = defaultdict(list)
        self._acceptance_dossiers: dict[str, FinalAcceptanceDossier] = {}
        self._acceptance_events: dict[str, list[FinalAcceptanceEvent]] = defaultdict(list)
        self._final_distributions: dict[str, FinalDistributionBundle] = {}

    @property
    def durability_mode(self) -> str:
        return "memory"

    def verify_integrity(self) -> dict[str, str]:
        return {"status": "ok"}

    def refresh(self) -> None:
        """Synchronize external durable state; memory stores are already current."""

    def add_acceptance_dossier_with_event(
        self,
        dossier: FinalAcceptanceDossier,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[FinalAcceptanceDossier, FinalAcceptanceEvent]:
        with self._lock:
            existing = self._acceptance_dossiers.get(dossier.id)
            if existing is not None:
                if existing != dossier:
                    raise ConflictError(f"acceptance dossier already exists: {dossier.id}")
                events = self._acceptance_events[dossier.id]
                return self._copy(existing), self._copy(events[0])
            event = FinalAcceptanceEvent(
                id=new_id("acceptanceevt"),
                dossier_id=dossier.id,
                tenant_id=dossier.tenant_id,
                project_id=dossier.project_id,
                sequence=1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._acceptance_dossiers[dossier.id] = self._copy(dossier)
            self._acceptance_events[dossier.id].append(self._copy(event))
            return self._copy(dossier), self._copy(event)

    def get_acceptance_dossier(
        self, tenant_id: str, dossier_id: str
    ) -> FinalAcceptanceDossier:
        with self._lock:
            dossier = self._acceptance_dossiers.get(dossier_id)
            if dossier is None or dossier.tenant_id != tenant_id:
                raise NotFoundError(f"acceptance dossier not found: {dossier_id}")
            return self._copy(dossier)

    def list_acceptance_dossiers(
        self, tenant_id: str
    ) -> tuple[FinalAcceptanceDossier, ...]:
        with self._lock:
            return tuple(
                self._copy(item)
                for item in sorted(
                    self._acceptance_dossiers.values(),
                    key=lambda value: (value.created_at, value.id),
                )
                if item.tenant_id == tenant_id
                and (active_project_id() is None or item.project_id == active_project_id())
            )

    def list_acceptance_events(
        self, tenant_id: str, dossier_id: str
    ) -> tuple[FinalAcceptanceEvent, ...]:
        self.get_acceptance_dossier(tenant_id, dossier_id)
        with self._lock:
            return tuple(
                self._copy(item) for item in self._acceptance_events[dossier_id]
            )

    def save_acceptance_dossier_with_event(
        self,
        dossier: FinalAcceptanceDossier,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[FinalAcceptanceDossier, FinalAcceptanceEvent]:
        with self._lock:
            current = self._acceptance_dossiers.get(dossier.id)
            if current is None or current.tenant_id != dossier.tenant_id:
                raise NotFoundError(f"acceptance dossier not found: {dossier.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "acceptance dossier version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            events = self._acceptance_events[dossier.id]
            event = FinalAcceptanceEvent(
                id=new_id("acceptanceevt"),
                dossier_id=dossier.id,
                tenant_id=dossier.tenant_id,
                project_id=dossier.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._acceptance_dossiers[dossier.id] = self._copy(dossier)
            events.append(self._copy(event))
            return self._copy(dossier), self._copy(event)

    def add_final_distribution(
        self, distribution: FinalDistributionBundle
    ) -> FinalDistributionBundle:
        with self._lock:
            existing = self._final_distributions.get(distribution.id)
            if existing is not None:
                if existing != distribution:
                    raise ConflictError(
                        f"final distribution already exists: {distribution.id}"
                    )
                return self._copy(existing)
            self._final_distributions[distribution.id] = self._copy(distribution)
            return self._copy(distribution)

    def get_final_distribution(
        self, tenant_id: str, distribution_id: str
    ) -> FinalDistributionBundle:
        with self._lock:
            distribution = self._final_distributions.get(distribution_id)
            if distribution is None or distribution.tenant_id != tenant_id:
                raise NotFoundError(f"final distribution not found: {distribution_id}")
            return self._copy(distribution)

    def list_final_distributions(
        self, tenant_id: str
    ) -> tuple[FinalDistributionBundle, ...]:
        with self._lock:
            return tuple(
                self._copy(item)
                for item in sorted(
                    self._final_distributions.values(),
                    key=lambda value: (value.created_at, value.id),
                )
                if item.tenant_id == tenant_id
                and (active_project_id() is None or item.project_id == active_project_id())
            )

    def add_release_with_event(
        self,
        release: ReleaseRun,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[ReleaseRun, ReleaseEvent]:
        with self._lock:
            existing = self._release_runs.get(release.id)
            if existing is not None:
                if existing != release:
                    raise ConflictError(f"release already exists: {release.id}")
                events = self._release_events[release.id]
                return self._copy(existing), self._copy(events[0])
            event = ReleaseEvent(
                id=new_id("releaseevt"),
                release_id=release.id,
                tenant_id=release.tenant_id,
                project_id=release.project_id,
                sequence=1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._release_runs[release.id] = self._copy(release)
            self._release_events[release.id].append(self._copy(event))
            return self._copy(release), self._copy(event)

    def get_release(self, tenant_id: str, release_id: str) -> ReleaseRun:
        with self._lock:
            release = self._release_runs.get(release_id)
            if release is None or release.tenant_id != tenant_id:
                raise NotFoundError(f"release not found: {release_id}")
            return self._copy(release)

    def list_releases(self, tenant_id: str) -> tuple[ReleaseRun, ...]:
        with self._lock:
            return tuple(
                self._copy(release)
                for release in sorted(
                    self._release_runs.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if release.tenant_id == tenant_id
                and (active_project_id() is None or release.project_id == active_project_id())
            )

    def list_release_events(
        self, tenant_id: str, release_id: str
    ) -> tuple[ReleaseEvent, ...]:
        self.get_release(tenant_id, release_id)
        with self._lock:
            return tuple(self._copy(item) for item in self._release_events[release_id])

    def get_release_target(
        self, tenant_id: str, target_id: str
    ) -> ReleaseTargetState:
        project_id = active_project_id()
        if project_id is None:
            raise NotFoundError("release target lookup requires a project context")
        key = f"{tenant_id}:{project_id}:{target_id}"
        with self._lock:
            target = self._release_targets.get(key)
            if target is None:
                raise NotFoundError(f"release target not found: {target_id}")
            return self._copy(target)

    def list_release_targets(self, tenant_id: str) -> tuple[ReleaseTargetState, ...]:
        with self._lock:
            return tuple(
                self._copy(target)
                for target in sorted(
                    self._release_targets.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if target.tenant_id == tenant_id
                and (active_project_id() is None or target.project_id == active_project_id())
            )

    def save_release_with_event(
        self,
        release: ReleaseRun,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[ReleaseRun, ReleaseEvent]:
        with self._lock:
            current = self._release_runs.get(release.id)
            if current is None or current.tenant_id != release.tenant_id:
                raise NotFoundError(f"release not found: {release.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "release version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            events = self._release_events[release.id]
            event = ReleaseEvent(
                id=new_id("releaseevt"),
                release_id=release.id,
                tenant_id=release.tenant_id,
                project_id=release.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._release_runs[release.id] = self._copy(release)
            events.append(self._copy(event))
            return self._copy(release), self._copy(event)

    def activate_release(
        self,
        release: ReleaseRun,
        target: ReleaseTargetState,
        *,
        expected_release_version: int,
        expected_target_version: int | None,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[ReleaseRun, ReleaseTargetState, ReleaseEvent]:
        assert_same_project(release.project_id, target.project_id)
        key = f"{target.tenant_id}:{target.project_id}:{target.target_id}"
        with self._lock:
            current = self._release_runs.get(release.id)
            if current is None or current.tenant_id != release.tenant_id:
                raise NotFoundError(f"release not found: {release.id}")
            if current.version != expected_release_version:
                raise ConflictError(
                    "release version changed: "
                    f"expected {expected_release_version}, actual {current.version}"
                )
            current_target = self._release_targets.get(key)
            if expected_target_version is None:
                if current_target is not None:
                    raise ConflictError("release target was created concurrently")
            elif current_target is None or current_target.version != expected_target_version:
                actual = None if current_target is None else current_target.version
                raise ConflictError(
                    "release target version changed: "
                    f"expected {expected_target_version}, actual {actual}"
                )
            events = self._release_events[release.id]
            event = ReleaseEvent(
                id=new_id("releaseevt"),
                release_id=release.id,
                tenant_id=release.tenant_id,
                project_id=release.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._release_runs[release.id] = self._copy(release)
            self._release_targets[key] = self._copy(target)
            events.append(self._copy(event))
            return self._copy(release), self._copy(target), self._copy(event)

    @staticmethod
    def _copy[T](value: T) -> T:
        project_id = getattr(value, "project_id", None)
        if isinstance(project_id, str):
            assert_project_access(project_id)
        if hasattr(value, "model_copy"):
            return value.model_copy(deep=True)
        return value

    def add_artifact_bundle(self, bundle: ArtifactBundle) -> ArtifactBundle:
        with self._lock:
            existing = self._artifact_bundles.get(bundle.id)
            if existing is not None:
                if existing == bundle:
                    return self._copy(existing)
                raise ConflictError(f"artifact bundle already exists: {bundle.id}")
            self._artifact_bundles[bundle.id] = self._copy(bundle)
            return self._copy(bundle)

    def get_artifact_bundle(self, tenant_id: str, bundle_id: str) -> ArtifactBundle:
        with self._lock:
            bundle = self._artifact_bundles.get(bundle_id)
            if bundle is None or bundle.tenant_id != tenant_id:
                raise NotFoundError(f"artifact bundle not found: {bundle_id}")
            return self._copy(bundle)

    def list_artifact_bundles(
        self,
        tenant_id: str,
        *,
        task_id: str | None = None,
    ) -> tuple[ArtifactBundle, ...]:
        with self._lock:
            return tuple(
                self._copy(bundle)
                for bundle in sorted(
                    self._artifact_bundles.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if bundle.tenant_id == tenant_id
                and (active_project_id() is None or bundle.project_id == active_project_id())
                and (task_id is None or bundle.task_id == task_id)
            )

    def add_sandbox_run_with_event(
        self,
        run: SandboxRun,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[SandboxRun, SandboxRunEvent]:
        with self._lock:
            if run.id in self._sandbox_runs:
                raise ConflictError(f"sandbox run already exists: {run.id}")
            if run.execution_key is not None:
                existing = self.find_sandbox_run_by_execution_key(
                    run.tenant_id, run.execution_key
                )
                if existing is not None and existing.id != run.id:
                    raise ConflictError(
                        f"sandbox execution key already claimed: {run.execution_key}"
                    )
            event = SandboxRunEvent(
                id=new_id("sandboxevt"),
                sandbox_run_id=run.id,
                bundle_id=run.bundle_id,
                task_id=run.task_id,
                tenant_id=run.tenant_id,
                project_id=run.project_id,
                sequence=1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._sandbox_runs[run.id] = self._copy(run)
            self._sandbox_events[run.id].append(self._copy(event))
            return self._copy(run), self._copy(event)

    def get_sandbox_run(self, tenant_id: str, run_id: str) -> SandboxRun:
        with self._lock:
            run = self._sandbox_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"sandbox run not found: {run_id}")
            return self._copy(run)

    def list_sandbox_runs(
        self,
        tenant_id: str,
        *,
        task_id: str | None = None,
    ) -> tuple[SandboxRun, ...]:
        with self._lock:
            return tuple(
                self._copy(run)
                for run in sorted(
                    self._sandbox_runs.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if run.tenant_id == tenant_id
                and (active_project_id() is None or run.project_id == active_project_id())
                and (task_id is None or run.task_id == task_id)
            )

    def list_all_sandbox_runs(self) -> tuple[SandboxRun, ...]:
        with self._lock:
            return tuple(
                self._copy(run)
                for run in sorted(
                    self._sandbox_runs.values(),
                    key=lambda item: (item.created_at, item.id),
                )
            )

    def find_sandbox_run_by_execution_key(
        self, tenant_id: str, execution_key: str
    ) -> SandboxRun | None:
        with self._lock:
            for run in self._sandbox_runs.values():
                if run.tenant_id == tenant_id and run.execution_key == execution_key:
                    return self._copy(run)
            return None

    def save_sandbox_run_with_event(
        self,
        run: SandboxRun,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[SandboxRun, SandboxRunEvent]:
        with self._lock:
            current = self._sandbox_runs.get(run.id)
            if current is None or current.tenant_id != run.tenant_id:
                raise NotFoundError(f"sandbox run not found: {run.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "sandbox run version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            events = self._sandbox_events[run.id]
            event = SandboxRunEvent(
                id=new_id("sandboxevt"),
                sandbox_run_id=run.id,
                bundle_id=run.bundle_id,
                task_id=run.task_id,
                tenant_id=run.tenant_id,
                project_id=run.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._sandbox_runs[run.id] = self._copy(run)
            events.append(self._copy(event))
            return self._copy(run), self._copy(event)

    def list_sandbox_run_events(
        self, tenant_id: str, run_id: str
    ) -> tuple[SandboxRunEvent, ...]:
        with self._lock:
            self.get_sandbox_run(tenant_id, run_id)
            return tuple(self._copy(item) for item in self._sandbox_events[run_id])

    def add_identity_session_with_event(
        self,
        session: IdentitySession,
        *,
        issuer_actor_id: str,
        reason: str,
    ) -> tuple[IdentitySession, IdentityAuditEvent]:
        with self._lock:
            if session.id in self._identity_sessions:
                raise ConflictError(f"identity session already exists: {session.id}")
            events = self._identity_events[session.tenant_id]
            event = IdentityAuditEvent(
                id=new_id("identityevt"),
                tenant_id=session.tenant_id,
                sequence=len(events) + 1,
                event_type="identity.session_issued",
                issuer_actor_id=issuer_actor_id,
                subject_actor_id=session.actor_id,
                subject_type=session.subject_type,
                session_id=session.id,
                roles=session.roles,
                token_sha256=session.token_sha256,
                expires_at=session.expires_at,
                reason=reason,
            )
            self._identity_sessions[session.id] = self._copy(session)
            events.append(self._copy(event))
            return self._copy(session), self._copy(event)

    def get_identity_session(self, tenant_id: str, session_id: str) -> IdentitySession:
        with self._lock:
            session = self._identity_sessions.get(session_id)
            if session is None or session.tenant_id != tenant_id:
                raise NotFoundError(f"identity session not found: {session_id}")
            return self._copy(session)

    def save_identity_session_with_event(
        self,
        session: IdentitySession,
        *,
        expected_version: int,
        issuer_actor_id: str,
        reason: str,
    ) -> tuple[IdentitySession, IdentityAuditEvent]:
        with self._lock:
            current = self._identity_sessions.get(session.id)
            if current is None or current.tenant_id != session.tenant_id:
                raise NotFoundError(f"identity session not found: {session.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "identity session version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            events = self._identity_events[session.tenant_id]
            event = IdentityAuditEvent(
                id=new_id("identityevt"),
                tenant_id=session.tenant_id,
                sequence=len(events) + 1,
                event_type="identity.session_revoked",
                issuer_actor_id=issuer_actor_id,
                subject_actor_id=session.actor_id,
                subject_type=session.subject_type,
                session_id=session.id,
                roles=session.roles,
                token_sha256=session.token_sha256,
                expires_at=session.expires_at,
                reason=reason,
            )
            self._identity_sessions[session.id] = self._copy(session)
            events.append(self._copy(event))
            return self._copy(session), self._copy(event)

    def list_identity_events(self, tenant_id: str) -> tuple[IdentityAuditEvent, ...]:
        with self._lock:
            return tuple(self._copy(event) for event in self._identity_events[tenant_id])

    def create_task_with_event(
        self,
        task: Task,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[Task, TaskEvent]:
        with self._lock:
            if task.id in self._tasks:
                raise ConflictError(f"task already exists: {task.id}")
            if task.execution_key is not None:
                existing = self.find_task_by_execution_key(
                    task.tenant_id,
                    task.execution_key,
                )
                if existing is not None:
                    raise ConflictError(
                        f"task execution key already exists: {task.execution_key}"
                    )
            self._tasks[task.id] = self._copy(task)
            event = self._append_event_unlocked(task, event_type, actor_id, payload)
            return self._copy(task), self._copy(event)

    def get_task(self, tenant_id: str, task_id: str) -> Task:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None or task.tenant_id != tenant_id:
                raise NotFoundError(f"task not found: {task_id}")
            return self._copy(task)

    def list_tasks(self, tenant_id: str) -> tuple[Task, ...]:
        with self._lock:
            return tuple(
                self._copy(task)
                for task in sorted(
                    self._tasks.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if task.tenant_id == tenant_id
                and (active_project_id() is None or task.project_id == active_project_id())
            )

    def find_task_by_execution_key(
        self, tenant_id: str, execution_key: str
    ) -> Task | None:
        with self._lock:
            for task in self._tasks.values():
                if task.tenant_id == tenant_id and task.execution_key == execution_key:
                    return self._copy(task)
            return None

    def save_task_with_event(
        self,
        task: Task,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[Task, TaskEvent]:
        with self._lock:
            current = self._tasks.get(task.id)
            if current is None or current.tenant_id != task.tenant_id:
                raise NotFoundError(f"task not found: {task.id}")
            if current.version != expected_version:
                raise ConflictError(
                    f"task version changed: expected {expected_version}, actual {current.version}"
                )
            self._tasks[task.id] = self._copy(task)
            event = self._append_event_unlocked(task, event_type, actor_id, payload)
            return self._copy(task), self._copy(event)

    def _append_event_unlocked(
        self,
        task: Task,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> TaskEvent:
        events = self._task_events[task.id]
        event = TaskEvent(
            id=new_id("evt"),
            task_id=task.id,
            tenant_id=task.tenant_id,
            project_id=task.project_id,
            sequence=len(events) + 1,
            event_type=event_type,
            actor_id=actor_id,
            payload=payload,
        )
        events.append(event)
        return event

    def list_task_events(self, tenant_id: str, task_id: str) -> tuple[TaskEvent, ...]:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None or task.tenant_id != tenant_id:
                raise NotFoundError(f"task not found: {task_id}")
            return tuple(self._copy(event) for event in self._task_events[task_id])

    def register_role(self, role: RoleDefinition) -> None:
        with self._lock:
            existing = self._roles.get(role.id)
            if existing and existing != role:
                raise ConflictError(f"role conflicts with existing definition: {role.id}")
            self._roles[role.id] = role

    def list_roles(self) -> tuple[RoleDefinition, ...]:
        with self._lock:
            return tuple(sorted(self._roles.values(), key=lambda item: item.id))

    def get_role(self, role_id: str) -> RoleDefinition:
        with self._lock:
            role = self._roles.get(role_id)
            if role is None:
                raise NotFoundError(f"role not found: {role_id}")
            return role

    def register_lifecycle_definition(self, definition: LifecycleDefinition) -> None:
        with self._lock:
            if (
                self._lifecycle_definition is not None
                and self._lifecycle_definition != definition
            ):
                raise ConflictError(
                    f"lifecycle definition conflicts with existing definition: {definition.id}"
                )
            self._lifecycle_definition = definition
            self._lifecycle_stages = {
                stage.code: self._copy(stage) for stage in definition.stages
            }

    def get_lifecycle_definition(self) -> LifecycleDefinition:
        with self._lock:
            if self._lifecycle_definition is None:
                raise NotFoundError("lifecycle definition is not registered")
            return self._copy(self._lifecycle_definition)

    def list_lifecycle_stages(self) -> tuple[LifecycleStageDefinition, ...]:
        with self._lock:
            return tuple(
                self._copy(self._lifecycle_stages[code])
                for code in sorted(self._lifecycle_stages)
            )

    def get_lifecycle_stage(self, code: str) -> LifecycleStageDefinition:
        with self._lock:
            stage = self._lifecycle_stages.get(code)
            if stage is None:
                raise NotFoundError(f"lifecycle stage not found: {code}")
            return self._copy(stage)

    def create_lifecycle_run_with_event(
        self,
        run: LifecycleRun,
        *,
        event_type: str,
        actor_id: str,
        actor_role_id: str | None,
        payload: dict[str, Any],
    ) -> tuple[LifecycleRun, LifecycleEvent]:
        with self._lock:
            if run.id in self._lifecycle_runs:
                raise ConflictError(f"lifecycle run already exists: {run.id}")
            event = LifecycleEvent(
                id=new_id("lifecycleevt"),
                lifecycle_run_id=run.id,
                tenant_id=run.tenant_id,
                project_id=run.project_id,
                sequence=1,
                event_type=event_type,
                actor_id=actor_id,
                actor_role_id=actor_role_id,
                payload=payload,
            )
            self._lifecycle_runs[run.id] = self._copy(run)
            self._lifecycle_events[run.id].append(self._copy(event))
            return self._copy(run), self._copy(event)

    def get_lifecycle_run(self, tenant_id: str, run_id: str) -> LifecycleRun:
        with self._lock:
            run = self._lifecycle_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"lifecycle run not found: {run_id}")
            return self._copy(run)

    def list_lifecycle_runs(
        self,
        tenant_id: str,
        *,
        project_id: str | None = None,
    ) -> tuple[LifecycleRun, ...]:
        with self._lock:
            return tuple(
                self._copy(run)
                for run in sorted(
                    self._lifecycle_runs.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if run.tenant_id == tenant_id
                and (active_project_id() is None or run.project_id == active_project_id())
                and (project_id is None or run.project_id == project_id)
            )

    def save_lifecycle_run_with_event(
        self,
        run: LifecycleRun,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        actor_role_id: str | None,
        payload: dict[str, Any],
    ) -> tuple[LifecycleRun, LifecycleEvent]:
        with self._lock:
            current = self._lifecycle_runs.get(run.id)
            if current is None or current.tenant_id != run.tenant_id:
                raise NotFoundError(f"lifecycle run not found: {run.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "lifecycle run version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            event = self._new_lifecycle_event_unlocked(
                run,
                event_type=event_type,
                actor_id=actor_id,
                actor_role_id=actor_role_id,
                payload=payload,
            )
            self._lifecycle_runs[run.id] = self._copy(run)
            self._lifecycle_events[run.id].append(self._copy(event))
            return self._copy(run), self._copy(event)

    def save_lifecycle_run_with_signature_and_event(
        self,
        run: LifecycleRun,
        signature: LifecycleGateSignature,
        *,
        expected_version: int,
        event_type: str,
        payload: dict[str, Any],
    ) -> tuple[LifecycleRun, LifecycleGateSignature, LifecycleEvent]:
        with self._lock:
            current = self._lifecycle_runs.get(run.id)
            if current is None or current.tenant_id != run.tenant_id:
                raise NotFoundError(f"lifecycle run not found: {run.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "lifecycle run version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            if signature.lifecycle_run_id != run.id or signature.tenant_id != run.tenant_id:
                raise ConflictError("gate signature does not belong to lifecycle run")
            if signature.id in self._lifecycle_signatures:
                raise ConflictError(f"gate signature already exists: {signature.id}")
            for existing in self._lifecycle_signatures.values():
                if (
                    existing.lifecycle_run_id == run.id
                    and existing.stage_code == signature.stage_code
                    and existing.stage_revision == signature.stage_revision
                    and existing.signer_role_id == signature.signer_role_id
                ):
                    raise ConflictError(
                        "gate role already signed this lifecycle stage revision: "
                        f"{signature.signer_role_id}"
                    )
            event = self._new_lifecycle_event_unlocked(
                run,
                event_type=event_type,
                actor_id=signature.signer_actor_id,
                actor_role_id=signature.signer_role_id,
                payload=payload,
            )
            self._lifecycle_runs[run.id] = self._copy(run)
            self._lifecycle_signatures[signature.id] = self._copy(signature)
            self._lifecycle_events[run.id].append(self._copy(event))
            return self._copy(run), self._copy(signature), self._copy(event)

    def list_lifecycle_signatures(
        self, tenant_id: str, run_id: str
    ) -> tuple[LifecycleGateSignature, ...]:
        with self._lock:
            run = self._lifecycle_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"lifecycle run not found: {run_id}")
            return tuple(
                self._copy(signature)
                for signature in sorted(
                    self._lifecycle_signatures.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if signature.lifecycle_run_id == run_id
            )

    def list_lifecycle_events(
        self, tenant_id: str, run_id: str
    ) -> tuple[LifecycleEvent, ...]:
        with self._lock:
            run = self._lifecycle_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"lifecycle run not found: {run_id}")
            return tuple(self._copy(event) for event in self._lifecycle_events[run_id])

    def _new_lifecycle_event_unlocked(
        self,
        run: LifecycleRun,
        *,
        event_type: str,
        actor_id: str,
        actor_role_id: str | None,
        payload: dict[str, Any],
    ) -> LifecycleEvent:
        return LifecycleEvent(
            id=new_id("lifecycleevt"),
            lifecycle_run_id=run.id,
            tenant_id=run.tenant_id,
            project_id=run.project_id,
            sequence=len(self._lifecycle_events[run.id]) + 1,
            event_type=event_type,
            actor_id=actor_id,
            actor_role_id=actor_role_id,
            payload=payload,
        )

    def register_agent_skill(self, skill_id: str) -> None:
        with self._lock:
            self._agent_skill_ids.add(skill_id)

    def list_agent_skill_ids(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._agent_skill_ids))

    def register_template(self, template: AgentTemplate) -> None:
        with self._lock:
            existing = self._templates.get(template.id)
            if existing and existing != template:
                raise ConflictError(f"template conflicts with existing definition: {template.id}")
            self._templates[template.id] = template

    def list_templates(self) -> tuple[AgentTemplate, ...]:
        with self._lock:
            return tuple(
                sorted(
                    self._templates.values(),
                    key=lambda item: (item.id != "project-intake-v1", item.id),
                )
            )

    def get_template(self, template_id: str) -> AgentTemplate:
        with self._lock:
            template = self._templates.get(template_id)
            if template is None:
                raise NotFoundError(f"agent template not found: {template_id}")
            return template

    def add_instance(self, instance: AgentInstance) -> AgentInstance:
        with self._lock:
            if instance.id in self._instances:
                raise ConflictError(f"agent instance already exists: {instance.id}")
            self._instances[instance.id] = instance
            return instance

    def get_instance(self, tenant_id: str, instance_id: str) -> AgentInstance:
        with self._lock:
            instance = self._instances.get(instance_id)
            if instance is None or instance.tenant_id != tenant_id:
                raise NotFoundError(f"agent instance not found: {instance_id}")
            return self._copy(instance)

    def list_instances(
        self,
        tenant_id: str,
        *,
        project_id: str | None = None,
        role_id: str | None = None,
    ) -> tuple[AgentInstance, ...]:
        with self._lock:
            return tuple(
                self._copy(instance)
                for instance in sorted(
                    self._instances.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if instance.tenant_id == tenant_id
                and (active_project_id() is None or instance.project_id == active_project_id())
                and (project_id is None or instance.project_id == project_id)
                and (role_id is None or instance.role_id == role_id)
            )

    def add_harness_run(self, run: HarnessRun) -> HarnessRun:
        with self._lock:
            if run.id in self._harness_runs:
                raise ConflictError(f"harness run already exists: {run.id}")
            if run.execution_key is not None:
                existing = self.find_harness_run_by_execution_key(
                    run.tenant_id, run.execution_key
                )
                if existing is not None and existing.id != run.id:
                    raise ConflictError(
                        f"harness execution key already claimed: {run.execution_key}"
                    )
            self._harness_runs[run.id] = self._copy(run)
            return self._copy(run)

    def add_model_invocation_with_event(
        self,
        invocation: ModelInvocation,
        *,
        actor_id: str,
    ) -> tuple[ModelInvocation, ModelInvocationEvent]:
        with self._lock:
            existing = self._model_invocations.get(invocation.id)
            if existing is not None:
                if existing == invocation:
                    events = self._model_invocation_events[invocation.id]
                    return self._copy(existing), self._copy(events[0])
                raise ConflictError(f"model invocation already exists: {invocation.id}")
            for current in self._model_invocations.values():
                if (
                    current.tenant_id == invocation.tenant_id
                    and current.request_sha256 == invocation.request_sha256
                ):
                    events = self._model_invocation_events[current.id]
                    return self._copy(current), self._copy(events[0])
            event = ModelInvocationEvent(
                id=new_id("modelinvkevt"),
                invocation_id=invocation.id,
                tenant_id=invocation.tenant_id,
                project_id=invocation.project_id,
                sequence=1,
                event_type="model.invocation_requested",
                actor_id=actor_id,
                payload={
                    "run_id": invocation.run_id,
                    "iteration": invocation.iteration,
                    "model_id": invocation.model_id,
                    "request_sha256": invocation.request_sha256,
                    "context_policy_version": invocation.context_policy_version,
                    "context_character_count": invocation.context_character_count,
                    "estimated_input_tokens": invocation.estimated_input_tokens,
                    "original_observation_count": invocation.original_observation_count,
                    "deduplicated_observation_count": (
                        invocation.deduplicated_observation_count
                    ),
                    "semantic_content_preserved": invocation.semantic_content_preserved,
                },
            )
            self._model_invocations[invocation.id] = self._copy(invocation)
            self._model_invocation_events[invocation.id].append(self._copy(event))
            return self._copy(invocation), self._copy(event)

    def get_model_invocation(
        self, tenant_id: str, invocation_id: str
    ) -> ModelInvocation:
        with self._lock:
            invocation = self._model_invocations.get(invocation_id)
            if invocation is None or invocation.tenant_id != tenant_id:
                raise NotFoundError(f"model invocation not found: {invocation_id}")
            return self._copy(invocation)

    def find_model_invocation_by_request(
        self, tenant_id: str, request_sha256: str
    ) -> ModelInvocation | None:
        with self._lock:
            for invocation in self._model_invocations.values():
                if (
                    invocation.tenant_id == tenant_id
                    and invocation.request_sha256 == request_sha256
                ):
                    return self._copy(invocation)
            return None

    def list_model_invocations(
        self,
        tenant_id: str,
        *,
        status: ModelInvocationStatus | None = None,
    ) -> tuple[ModelInvocation, ...]:
        with self._lock:
            return tuple(
                self._copy(invocation)
                for invocation in sorted(
                    self._model_invocations.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if invocation.tenant_id == tenant_id
                and (active_project_id() is None or invocation.project_id == active_project_id())
                and (status is None or invocation.status == status)
            )

    def save_model_invocation_with_event(
        self,
        invocation: ModelInvocation,
        *,
        expected_version: int,
        actor_id: str,
    ) -> tuple[ModelInvocation, ModelInvocationEvent]:
        with self._lock:
            current = self._model_invocations.get(invocation.id)
            if current is None or current.tenant_id != invocation.tenant_id:
                raise NotFoundError(f"model invocation not found: {invocation.id}")
            if current.version != expected_version:
                raise ConflictError(
                    "model invocation version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            events = self._model_invocation_events[invocation.id]
            event = ModelInvocationEvent(
                id=new_id("modelinvkevt"),
                invocation_id=invocation.id,
                tenant_id=invocation.tenant_id,
                project_id=invocation.project_id,
                sequence=len(events) + 1,
                event_type="model.invocation_completed",
                actor_id=actor_id,
                payload={
                    "run_id": invocation.run_id,
                    "iteration": invocation.iteration,
                    "model_id": invocation.model_id,
                    "request_sha256": invocation.request_sha256,
                    "action_type": (
                        invocation.submitted_action.action_type
                        if invocation.submitted_action is not None
                        else None
                    ),
                },
            )
            self._model_invocations[invocation.id] = self._copy(invocation)
            events.append(self._copy(event))
            return self._copy(invocation), self._copy(event)

    def list_model_invocation_events(
        self, tenant_id: str, invocation_id: str
    ) -> tuple[ModelInvocationEvent, ...]:
        with self._lock:
            self.get_model_invocation(tenant_id, invocation_id)
            return tuple(
                self._copy(event)
                for event in self._model_invocation_events[invocation_id]
            )

    def get_harness_run(self, tenant_id: str, run_id: str) -> HarnessRun:
        with self._lock:
            run = self._harness_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"harness run not found: {run_id}")
            return self._copy(run)

    def list_harness_runs(self, tenant_id: str) -> tuple[HarnessRun, ...]:
        with self._lock:
            return tuple(
                self._copy(run)
                for run in sorted(
                    self._harness_runs.values(),
                    key=lambda item: (item.started_at, item.id),
                )
                if run.tenant_id == tenant_id
                and (active_project_id() is None or run.project_id == active_project_id())
            )

    def find_harness_run_by_execution_key(
        self, tenant_id: str, execution_key: str
    ) -> HarnessRun | None:
        with self._lock:
            for run in self._harness_runs.values():
                if run.tenant_id == tenant_id and run.execution_key == execution_key:
                    return self._copy(run)
            return None

    def save_harness_run(self, run: HarnessRun, *, expected_version: int) -> HarnessRun:
        with self._lock:
            current = self._harness_runs.get(run.id)
            if current is None or current.tenant_id != run.tenant_id:
                raise NotFoundError(f"harness run not found: {run.id}")
            if current.version != expected_version:
                raise ConflictError(
                    f"harness run version changed: expected {expected_version}, actual {current.version}"
                )
            self._harness_runs[run.id] = self._copy(run)
            return self._copy(run)

    def append_harness_event(
        self,
        tenant_id: str,
        run_id: str,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> HarnessRunEvent:
        with self._lock:
            run = self._harness_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"harness run not found: {run_id}")
            events = self._harness_events[run_id]
            event = HarnessRunEvent(
                id=new_id("runevt"),
                run_id=run.id,
                task_id=run.task_id,
                tenant_id=tenant_id,
                project_id=run.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            events.append(event)
            return self._copy(event)

    def list_harness_events(
        self, tenant_id: str, run_id: str
    ) -> tuple[HarnessRunEvent, ...]:
        with self._lock:
            run = self._harness_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"harness run not found: {run_id}")
            return tuple(self._copy(event) for event in self._harness_events[run_id])

    def add_checkpoint(self, checkpoint: HarnessCheckpoint) -> HarnessCheckpoint:
        with self._lock:
            run = self._harness_runs.get(checkpoint.run_id)
            if run is None or run.tenant_id != checkpoint.tenant_id:
                raise NotFoundError(f"harness run not found: {checkpoint.run_id}")
            self._checkpoints[checkpoint.run_id].append(self._copy(checkpoint))
            return self._copy(checkpoint)

    def list_checkpoints(
        self, tenant_id: str, run_id: str
    ) -> tuple[HarnessCheckpoint, ...]:
        with self._lock:
            run = self._harness_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"harness run not found: {run_id}")
            return tuple(self._copy(item) for item in self._checkpoints[run_id])

    def add_tool_execution(self, record: ToolExecutionRecord) -> ToolExecutionRecord:
        with self._lock:
            run = self._harness_runs.get(record.run_id)
            if run is None or run.tenant_id != record.tenant_id:
                raise NotFoundError(f"harness run not found: {record.run_id}")
            self._tool_executions[record.run_id].append(self._copy(record))
            return self._copy(record)

    def add_tool_execution_ledger(
        self, entry: ToolExecutionLedgerEntry
    ) -> ToolExecutionLedgerEntry:
        with self._lock:
            key = (entry.tenant_id, entry.execution_key)
            existing = self._tool_execution_ledger.get(key)
            if existing is not None:
                if existing == entry:
                    return self._copy(existing)
                raise ConflictError(
                    f"tool execution key already exists: {entry.execution_key}"
                )
            self._tool_execution_ledger[key] = self._copy(entry)
            return self._copy(entry)

    def get_tool_execution_ledger(
        self, tenant_id: str, execution_key: str
    ) -> ToolExecutionLedgerEntry | None:
        with self._lock:
            entry = self._tool_execution_ledger.get((tenant_id, execution_key))
            return self._copy(entry) if entry is not None else None

    def save_tool_execution_ledger(
        self,
        entry: ToolExecutionLedgerEntry,
        *,
        expected_version: int,
    ) -> ToolExecutionLedgerEntry:
        with self._lock:
            key = (entry.tenant_id, entry.execution_key)
            current = self._tool_execution_ledger.get(key)
            if current is None:
                raise NotFoundError(
                    f"tool execution ledger not found: {entry.execution_key}"
                )
            if current.version != expected_version:
                raise ConflictError(
                    "tool execution ledger version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            self._tool_execution_ledger[key] = self._copy(entry)
            return self._copy(entry)

    def list_tool_execution_ledger(
        self, tenant_id: str, run_id: str
    ) -> tuple[ToolExecutionLedgerEntry, ...]:
        with self._lock:
            return tuple(
                self._copy(entry)
                for entry in sorted(
                    self._tool_execution_ledger.values(),
                    key=lambda item: (item.created_at, item.execution_key),
                )
                if entry.tenant_id == tenant_id and entry.run_id == run_id
            )

    def list_tenant_tool_execution_ledger(
        self,
        tenant_id: str,
        *,
        status: ToolExecutionStatus | None = None,
    ) -> tuple[ToolExecutionLedgerEntry, ...]:
        with self._lock:
            return tuple(
                self._copy(entry)
                for entry in sorted(
                    self._tool_execution_ledger.values(),
                    key=lambda item: (item.created_at, item.execution_key),
                )
                if entry.tenant_id == tenant_id
                and (active_project_id() is None or entry.project_id == active_project_id())
                and (status is None or entry.status == status)
            )

    def reconcile_tool_execution_ledger(
        self,
        entry: ToolExecutionLedgerEntry,
        *,
        expected_version: int,
        reconciliation_key: str,
        decision: ToolReconciliationDecision,
        reconciler_id: str,
        reason: str,
        evidence_refs: tuple[str, ...],
        command_sha256: str,
        prior_status: ToolExecutionStatus,
    ) -> tuple[ToolExecutionLedgerEntry, ToolReconciliationEvent, bool]:
        with self._lock:
            key = (entry.tenant_id, entry.execution_key)
            current = self._tool_execution_ledger.get(key)
            if current is None:
                raise NotFoundError(
                    f"tool execution ledger not found: {entry.execution_key}"
                )
            events = self._tool_reconciliation_events[current.id]
            for existing in events:
                if existing.reconciliation_key != reconciliation_key:
                    continue
                if existing.command_sha256 != command_sha256:
                    raise ConflictError(
                        "reconciliation key was reused for a different decision: "
                        f"{reconciliation_key}"
                    )
                return self._copy(current), self._copy(existing), False
            if current.version != expected_version:
                raise ConflictError(
                    "tool execution ledger version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            if current.status != prior_status:
                raise ConflictError(
                    "tool execution ledger status changed: "
                    f"expected {prior_status}, actual {current.status}"
                )
            event = ToolReconciliationEvent(
                id=new_id("toolrecon"),
                ledger_id=current.id,
                execution_key=current.execution_key,
                reconciliation_key=reconciliation_key,
                tenant_id=current.tenant_id,
                project_id=current.project_id,
                run_id=current.run_id,
                task_id=current.task_id,
                tool_id=current.tool_id,
                attempt=current.attempt,
                sequence=len(events) + 1,
                decision=decision,
                prior_status=prior_status,
                resulting_status=entry.status,
                reconciler_id=reconciler_id,
                reason=reason,
                evidence_refs=evidence_refs,
                command_sha256=command_sha256,
                result_sha256=entry.result_sha256,
            )
            self._tool_execution_ledger[key] = self._copy(entry)
            events.append(self._copy(event))
            return self._copy(entry), self._copy(event), True

    def list_tool_reconciliation_events(
        self, tenant_id: str, execution_key: str
    ) -> tuple[ToolReconciliationEvent, ...]:
        with self._lock:
            entry = self._tool_execution_ledger.get((tenant_id, execution_key))
            if entry is None:
                raise NotFoundError(
                    f"tool execution ledger not found: {execution_key}"
                )
            return tuple(
                self._copy(event)
                for event in self._tool_reconciliation_events[entry.id]
            )

    def list_tool_executions(
        self, tenant_id: str, run_id: str
    ) -> tuple[ToolExecutionRecord, ...]:
        with self._lock:
            run = self._harness_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"harness run not found: {run_id}")
            return tuple(self._copy(item) for item in self._tool_executions[run_id])

    def register_model_profile(self, profile: ModelProfile) -> None:
        with self._lock:
            existing = self._model_profiles.get(profile.id)
            if existing and existing != profile:
                raise ConflictError(f"model profile conflicts with existing definition: {profile.id}")
            self._model_profiles[profile.id] = self._copy(profile)

    def list_model_profiles(self) -> tuple[ModelProfile, ...]:
        with self._lock:
            return tuple(
                self._copy(item)
                for item in sorted(self._model_profiles.values(), key=lambda value: value.id)
            )

    def get_model_profile(self, model_id: str) -> ModelProfile:
        with self._lock:
            profile = self._model_profiles.get(model_id)
            if profile is None:
                raise NotFoundError(f"model profile not found: {model_id}")
            return self._copy(profile)

    def save_routing_policy(self, policy: ModelRoutingPolicy) -> ModelRoutingPolicy:
        with self._lock:
            current = self._routing_policies.get(policy.tenant_id)
            if current and policy.version <= current.version:
                raise ConflictError(
                    f"routing policy version must increase: current {current.version}, received {policy.version}"
                )
            self._routing_policies[policy.tenant_id] = self._copy(policy)
            return self._copy(policy)

    def get_routing_policy(self, tenant_id: str) -> ModelRoutingPolicy | None:
        with self._lock:
            policy = self._routing_policies.get(tenant_id)
            return self._copy(policy) if policy else None

    def append_routing_event(
        self,
        tenant_id: str,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> ModelRoutingEvent:
        with self._lock:
            events = self._routing_events[tenant_id]
            event = ModelRoutingEvent(
                id=new_id("routeevt"),
                tenant_id=tenant_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            events.append(event)
            return self._copy(event)

    def list_routing_events(self, tenant_id: str) -> tuple[ModelRoutingEvent, ...]:
        with self._lock:
            return tuple(self._copy(item) for item in self._routing_events[tenant_id])

    def add_graph_run(self, run: GraphRun) -> GraphRun:
        with self._lock:
            if run.id in self._graph_runs:
                raise ConflictError(f"graph run already exists: {run.id}")
            if run.execution_key is not None:
                existing = self.find_graph_run_by_execution_key(
                    run.tenant_id, run.execution_key
                )
                if existing is not None and existing.id != run.id:
                    raise ConflictError(
                        f"graph execution key already claimed: {run.execution_key}"
                    )
            self._graph_runs[run.id] = self._copy(run)
            return self._copy(run)

    def get_graph_run(self, tenant_id: str, run_id: str) -> GraphRun:
        with self._lock:
            run = self._graph_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"graph run not found: {run_id}")
            return self._copy(run)

    def list_graph_runs(self, tenant_id: str) -> tuple[GraphRun, ...]:
        with self._lock:
            return tuple(
                self._copy(run)
                for run in sorted(
                    self._graph_runs.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if run.tenant_id == tenant_id
                and (active_project_id() is None or run.project_id == active_project_id())
            )

    def find_graph_run_by_execution_key(
        self, tenant_id: str, execution_key: str
    ) -> GraphRun | None:
        with self._lock:
            for run in self._graph_runs.values():
                if run.tenant_id == tenant_id and (
                    run.execution_key == execution_key
                    or execution_key in run.resume_execution_keys
                ):
                    return self._copy(run)
            return None

    def save_graph_run(self, run: GraphRun, *, expected_version: int) -> GraphRun:
        with self._lock:
            current = self._graph_runs.get(run.id)
            if current is None or current.tenant_id != run.tenant_id:
                raise NotFoundError(f"graph run not found: {run.id}")
            if current.version != expected_version:
                raise ConflictError(
                    f"graph run version changed: expected {expected_version}, actual {current.version}"
                )
            new_keys = set(run.resume_execution_keys) - set(current.resume_execution_keys)
            for execution_key in new_keys:
                existing = self.find_graph_run_by_execution_key(
                    run.tenant_id, execution_key
                )
                if existing is not None and existing.id != run.id:
                    raise ConflictError(
                        f"graph execution key already claimed: {execution_key}"
                    )
            self._graph_runs[run.id] = self._copy(run)
            return self._copy(run)

    def append_graph_event(
        self,
        tenant_id: str,
        run_id: str,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> GraphEvent:
        with self._lock:
            run = self._graph_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"graph run not found: {run_id}")
            events = self._graph_events[run_id]
            event = GraphEvent(
                id=new_id("graphevt"),
                graph_run_id=run_id,
                task_id=run.task_id,
                tenant_id=tenant_id,
                project_id=run.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            events.append(event)
            return self._copy(event)

    def list_graph_events(self, tenant_id: str, run_id: str) -> tuple[GraphEvent, ...]:
        with self._lock:
            run = self._graph_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"graph run not found: {run_id}")
            return tuple(self._copy(item) for item in self._graph_events[run_id])

    def add_graph_checkpoint(self, checkpoint: GraphCheckpoint) -> GraphCheckpoint:
        with self._lock:
            run = self._graph_runs.get(checkpoint.graph_run_id)
            if run is None or run.tenant_id != checkpoint.tenant_id:
                raise NotFoundError(f"graph run not found: {checkpoint.graph_run_id}")
            self._graph_checkpoints[checkpoint.graph_run_id].append(self._copy(checkpoint))
            return self._copy(checkpoint)

    def list_graph_checkpoints(
        self, tenant_id: str, run_id: str
    ) -> tuple[GraphCheckpoint, ...]:
        with self._lock:
            run = self._graph_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"graph run not found: {run_id}")
            return tuple(self._copy(item) for item in self._graph_checkpoints[run_id])

    def add_graph_node_execution(
        self, execution: GraphNodeExecution
    ) -> GraphNodeExecution:
        with self._lock:
            run = self._graph_runs.get(execution.graph_run_id)
            if run is None or run.tenant_id != execution.tenant_id:
                raise NotFoundError(f"graph run not found: {execution.graph_run_id}")
            if execution.tool_execution_key is not None:
                existing = self.find_graph_node_execution_by_tool_key(
                    execution.tenant_id,
                    execution.graph_run_id,
                    execution.tool_execution_key,
                )
                if existing is not None:
                    if existing == execution:
                        return self._copy(existing)
                    raise ConflictError(
                        "graph node tool execution key already exists: "
                        f"{execution.tool_execution_key}"
                    )
            self._graph_node_executions[execution.graph_run_id].append(self._copy(execution))
            return self._copy(execution)

    def find_graph_node_execution_by_tool_key(
        self,
        tenant_id: str,
        run_id: str,
        execution_key: str,
    ) -> GraphNodeExecution | None:
        with self._lock:
            run = self._graph_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"graph run not found: {run_id}")
            for execution in self._graph_node_executions[run_id]:
                if execution.tool_execution_key == execution_key:
                    return self._copy(execution)
            return None

    def list_graph_node_executions(
        self, tenant_id: str, run_id: str
    ) -> tuple[GraphNodeExecution, ...]:
        with self._lock:
            run = self._graph_runs.get(run_id)
            if run is None or run.tenant_id != tenant_id:
                raise NotFoundError(f"graph run not found: {run_id}")
            return tuple(self._copy(item) for item in self._graph_node_executions[run_id])

    def add_optimization_candidate_with_event(
        self,
        candidate: OptimizationCandidate,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[OptimizationCandidate, OptimizationCandidateEvent]:
        with self._lock:
            if candidate.id in self._optimization_candidates:
                raise ConflictError(
                    f"optimization candidate already exists: {candidate.id}"
                )
            for existing in self._optimization_candidates.values():
                if (
                    existing.tenant_id == candidate.tenant_id
                    and existing.target_type == candidate.target_type
                    and existing.target_id == candidate.target_id
                    and existing.candidate_version == candidate.candidate_version
                ):
                    raise ConflictError(
                        "optimization candidate version already exists for target: "
                        f"{candidate.target_id}/{candidate.candidate_version}"
                    )
            event = OptimizationCandidateEvent(
                id=new_id("optevt"),
                candidate_id=candidate.id,
                tenant_id=candidate.tenant_id,
                project_id=candidate.project_id,
                sequence=1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._optimization_candidates[candidate.id] = self._copy(candidate)
            self._optimization_candidate_events[candidate.id].append(self._copy(event))
            return self._copy(candidate), self._copy(event)

    def add_optimization_failure_observation(
        self, observation: OptimizationFailureObservation
    ) -> OptimizationFailureObservation:
        with self._lock:
            existing = self._optimization_failure_observations.get(observation.id)
            if existing is not None:
                if existing == observation:
                    return self._copy(existing)
                raise ConflictError(
                    f"optimization observation conflicts: {observation.id}"
                )
            self._optimization_failure_observations[observation.id] = self._copy(
                observation
            )
            return self._copy(observation)

    def list_optimization_failure_observations(
        self, tenant_id: str
    ) -> tuple[OptimizationFailureObservation, ...]:
        with self._lock:
            return tuple(
                self._copy(observation)
                for observation in sorted(
                    self._optimization_failure_observations.values(),
                    key=lambda item: (item.observed_at, item.id),
                )
                if observation.tenant_id == tenant_id
                and (active_project_id() is None or observation.project_id == active_project_id())
            )

    def get_optimization_candidate(
        self, tenant_id: str, candidate_id: str
    ) -> OptimizationCandidate:
        with self._lock:
            candidate = self._optimization_candidates.get(candidate_id)
            if candidate is None or candidate.tenant_id != tenant_id:
                raise NotFoundError(
                    f"optimization candidate not found: {candidate_id}"
                )
            return self._copy(candidate)

    def list_optimization_candidates(
        self,
        tenant_id: str,
        *,
        target_type: OptimizationTargetType | None = None,
        target_id: str | None = None,
    ) -> tuple[OptimizationCandidate, ...]:
        with self._lock:
            return tuple(
                self._copy(candidate)
                for candidate in sorted(
                    self._optimization_candidates.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if candidate.tenant_id == tenant_id
                and (active_project_id() is None or candidate.project_id == active_project_id())
                and (target_type is None or candidate.target_type == target_type)
                and (target_id is None or candidate.target_id == target_id)
            )

    def save_optimization_candidate_with_evaluation_and_event(
        self,
        candidate: OptimizationCandidate,
        evaluation: OptimizationEvaluation,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[OptimizationCandidate, OptimizationEvaluation, OptimizationCandidateEvent]:
        with self._lock:
            current = self._optimization_candidates.get(candidate.id)
            if current is None or current.tenant_id != candidate.tenant_id:
                raise NotFoundError(
                    f"optimization candidate not found: {candidate.id}"
                )
            if current.version != expected_version:
                raise ConflictError(
                    "optimization candidate version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            if evaluation.id in self._optimization_evaluations:
                raise ConflictError(
                    f"optimization evaluation already exists: {evaluation.id}"
                )
            if evaluation.candidate_id != candidate.id:
                raise ConflictError("optimization evaluation candidate mismatch")
            events = self._optimization_candidate_events[candidate.id]
            event = OptimizationCandidateEvent(
                id=new_id("optevt"),
                candidate_id=candidate.id,
                tenant_id=candidate.tenant_id,
                project_id=candidate.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._optimization_candidates[candidate.id] = self._copy(candidate)
            self._optimization_evaluations[evaluation.id] = self._copy(evaluation)
            events.append(self._copy(event))
            return self._copy(candidate), self._copy(evaluation), self._copy(event)

    def save_optimization_candidate_with_event(
        self,
        candidate: OptimizationCandidate,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[OptimizationCandidate, OptimizationCandidateEvent]:
        with self._lock:
            current = self._optimization_candidates.get(candidate.id)
            if current is None or current.tenant_id != candidate.tenant_id:
                raise NotFoundError(
                    f"optimization candidate not found: {candidate.id}"
                )
            if current.version != expected_version:
                raise ConflictError(
                    "optimization candidate version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            events = self._optimization_candidate_events[candidate.id]
            event = OptimizationCandidateEvent(
                id=new_id("optevt"),
                candidate_id=candidate.id,
                tenant_id=candidate.tenant_id,
                project_id=candidate.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._optimization_candidates[candidate.id] = self._copy(candidate)
            events.append(self._copy(event))
            return self._copy(candidate), self._copy(event)

    def list_optimization_candidate_events(
        self, tenant_id: str, candidate_id: str
    ) -> tuple[OptimizationCandidateEvent, ...]:
        with self._lock:
            self.get_optimization_candidate(tenant_id, candidate_id)
            return tuple(
                self._copy(event)
                for event in self._optimization_candidate_events[candidate_id]
            )

    def list_optimization_evaluations(
        self, tenant_id: str, candidate_id: str
    ) -> tuple[OptimizationEvaluation, ...]:
        with self._lock:
            self.get_optimization_candidate(tenant_id, candidate_id)
            return tuple(
                self._copy(self._optimization_evaluations[evaluation_id])
                for evaluation_id in self._optimization_candidates[
                    candidate_id
                ].evaluation_ids
            )

    def get_optimization_deployment(
        self, tenant_id: str, deployment_id: str
    ) -> OptimizationDeployment:
        with self._lock:
            deployment = self._optimization_deployments.get(deployment_id)
            if deployment is None or deployment.tenant_id != tenant_id:
                raise NotFoundError(
                    f"optimization deployment not found: {deployment_id}"
                )
            return self._copy(deployment)

    def find_optimization_deployment(
        self,
        tenant_id: str,
        target_type: OptimizationTargetType,
        target_id: str,
    ) -> OptimizationDeployment | None:
        with self._lock:
            for deployment in self._optimization_deployments.values():
                if (
                    deployment.tenant_id == tenant_id
                    and (
                        active_project_id() is None
                        or deployment.project_id == active_project_id()
                    )
                    and deployment.target_type == target_type
                    and deployment.target_id == target_id
                ):
                    return self._copy(deployment)
            return None

    def list_optimization_deployments(
        self, tenant_id: str
    ) -> tuple[OptimizationDeployment, ...]:
        with self._lock:
            return tuple(
                self._copy(deployment)
                for deployment in sorted(
                    self._optimization_deployments.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if deployment.tenant_id == tenant_id
                and (active_project_id() is None or deployment.project_id == active_project_id())
            )

    def promote_optimization_candidate(
        self,
        candidate: OptimizationCandidate,
        deployment: OptimizationDeployment,
        *,
        expected_candidate_version: int,
        expected_deployment_version: int | None,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[OptimizationCandidate, OptimizationDeployment, OptimizationCandidateEvent]:
        with self._lock:
            current_candidate = self._optimization_candidates.get(candidate.id)
            if current_candidate is None or current_candidate.tenant_id != candidate.tenant_id:
                raise NotFoundError(
                    f"optimization candidate not found: {candidate.id}"
                )
            if current_candidate.version != expected_candidate_version:
                raise ConflictError(
                    "optimization candidate version changed: "
                    f"expected {expected_candidate_version}, actual {current_candidate.version}"
                )
            current_deployment = self._optimization_deployments.get(deployment.id)
            if expected_deployment_version is None:
                if current_deployment is not None:
                    raise ConflictError("optimization deployment was created concurrently")
            elif (
                current_deployment is None
                or current_deployment.version != expected_deployment_version
            ):
                actual = None if current_deployment is None else current_deployment.version
                raise ConflictError(
                    "optimization deployment version changed: "
                    f"expected {expected_deployment_version}, actual {actual}"
                )
            events = self._optimization_candidate_events[candidate.id]
            event = OptimizationCandidateEvent(
                id=new_id("optevt"),
                candidate_id=candidate.id,
                tenant_id=candidate.tenant_id,
                project_id=candidate.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._optimization_candidates[candidate.id] = self._copy(candidate)
            self._optimization_deployments[deployment.id] = self._copy(deployment)
            events.append(self._copy(event))
            return self._copy(candidate), self._copy(deployment), self._copy(event)

    def save_optimization_deployment_with_event(
        self,
        deployment: OptimizationDeployment,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
        candidate: OptimizationCandidate | None = None,
        expected_candidate_version: int | None = None,
    ) -> tuple[OptimizationDeployment, OptimizationDeploymentEvent]:
        with self._lock:
            current = self._optimization_deployments.get(deployment.id)
            if current is None or current.tenant_id != deployment.tenant_id:
                raise NotFoundError(
                    f"optimization deployment not found: {deployment.id}"
                )
            if current.version != expected_version:
                raise ConflictError(
                    "optimization deployment version changed: "
                    f"expected {expected_version}, actual {current.version}"
                )
            if candidate is not None:
                current_candidate = self._optimization_candidates.get(candidate.id)
                if (
                    current_candidate is None
                    or current_candidate.tenant_id != candidate.tenant_id
                ):
                    raise NotFoundError(
                        f"optimization candidate not found: {candidate.id}"
                    )
                if (
                    expected_candidate_version is None
                    or current_candidate.version != expected_candidate_version
                ):
                    raise ConflictError("optimization rollback candidate version changed")
            events = self._optimization_deployment_events[deployment.id]
            event = OptimizationDeploymentEvent(
                id=new_id("optdepevt"),
                deployment_id=deployment.id,
                tenant_id=deployment.tenant_id,
                project_id=deployment.project_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._optimization_deployments[deployment.id] = self._copy(deployment)
            if candidate is not None:
                self._optimization_candidates[candidate.id] = self._copy(candidate)
            events.append(self._copy(event))
            return self._copy(deployment), self._copy(event)

    def list_optimization_deployment_events(
        self, tenant_id: str, deployment_id: str
    ) -> tuple[OptimizationDeploymentEvent, ...]:
        with self._lock:
            self.get_optimization_deployment(tenant_id, deployment_id)
            return tuple(
                self._copy(event)
                for event in self._optimization_deployment_events[deployment_id]
            )

    def add_memory(self, memory: MemoryRecord) -> MemoryRecord:
        with self._lock:
            if memory.id in self._memories:
                raise ConflictError(f"memory already exists: {memory.id}")
            self._memories[memory.id] = self._copy(memory)
            return self._copy(memory)

    def add_memory_with_event(
        self,
        memory: MemoryRecord,
        *,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[MemoryRecord, MemoryEvent]:
        with self._lock:
            if memory.id in self._memories:
                raise ConflictError(f"memory already exists: {memory.id}")
            event = MemoryEvent(
                id=new_id("memoryevt"),
                memory_id=memory.id,
                tenant_id=memory.tenant_id,
                sequence=1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._memories[memory.id] = self._copy(memory)
            self._memory_events[memory.id].append(self._copy(event))
            return self._copy(memory), self._copy(event)

    def get_memory(self, tenant_id: str, memory_id: str) -> MemoryRecord:
        with self._lock:
            memory = self._memories.get(memory_id)
            if memory is None or memory.tenant_id != tenant_id:
                raise NotFoundError(f"memory not found: {memory_id}")
            return self._copy(memory)

    def save_memory(self, memory: MemoryRecord, *, expected_version: int) -> MemoryRecord:
        with self._lock:
            current = self._memories.get(memory.id)
            if current is None or current.tenant_id != memory.tenant_id:
                raise NotFoundError(f"memory not found: {memory.id}")
            if current.version != expected_version:
                raise ConflictError(
                    f"memory version changed: expected {expected_version}, actual {current.version}"
                )
            self._memories[memory.id] = self._copy(memory)
            return self._copy(memory)

    def save_memory_with_event(
        self,
        memory: MemoryRecord,
        *,
        expected_version: int,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[MemoryRecord, MemoryEvent]:
        with self._lock:
            current = self._memories.get(memory.id)
            if current is None or current.tenant_id != memory.tenant_id:
                raise NotFoundError(f"memory not found: {memory.id}")
            if current.version != expected_version:
                raise ConflictError(
                    f"memory version changed: expected {expected_version}, actual {current.version}"
                )
            events = self._memory_events[memory.id]
            event = MemoryEvent(
                id=new_id("memoryevt"),
                memory_id=memory.id,
                tenant_id=memory.tenant_id,
                sequence=len(events) + 1,
                event_type=event_type,
                actor_id=actor_id,
                payload=payload,
            )
            self._memories[memory.id] = self._copy(memory)
            events.append(self._copy(event))
            return self._copy(memory), self._copy(event)

    def supersede_memories(
        self,
        candidate: MemoryRecord,
        prior: MemoryRecord,
        *,
        expected_candidate_version: int,
        expected_prior_version: int,
        actor_id: str,
        payload: dict[str, Any],
    ) -> tuple[MemoryRecord, MemoryRecord, MemoryEvent]:
        with self._lock:
            current_candidate = self._memories.get(candidate.id)
            current_prior = self._memories.get(prior.id)
            if current_candidate is None or current_candidate.tenant_id != candidate.tenant_id:
                raise NotFoundError(f"memory not found: {candidate.id}")
            if current_prior is None or current_prior.tenant_id != prior.tenant_id:
                raise NotFoundError(f"memory not found: {prior.id}")
            if current_candidate.version != expected_candidate_version:
                raise ConflictError("candidate memory version changed")
            if current_prior.version != expected_prior_version:
                raise ConflictError("prior memory version changed")
            events = self._memory_events[candidate.id]
            event = MemoryEvent(
                id=new_id("memoryevt"),
                memory_id=candidate.id,
                tenant_id=candidate.tenant_id,
                sequence=len(events) + 1,
                event_type="memory.superseded_prior",
                actor_id=actor_id,
                payload=payload,
            )
            self._memories[candidate.id] = self._copy(candidate)
            self._memories[prior.id] = self._copy(prior)
            events.append(self._copy(event))
            return self._copy(candidate), self._copy(prior), self._copy(event)

    def list_memory_events(
        self, tenant_id: str, memory_id: str
    ) -> tuple[MemoryEvent, ...]:
        self.get_memory(tenant_id, memory_id)
        with self._lock:
            return tuple(self._copy(item) for item in self._memory_events[memory_id])

    def add_memory_reflection(
        self, reflection: MemoryReflectionRun
    ) -> MemoryReflectionRun:
        with self._lock:
            if reflection.id in self._memory_reflections:
                raise ConflictError(f"memory reflection already exists: {reflection.id}")
            self._memory_reflections[reflection.id] = self._copy(reflection)
            return self._copy(reflection)

    def list_memory_reflections(
        self, tenant_id: str
    ) -> tuple[MemoryReflectionRun, ...]:
        with self._lock:
            return tuple(
                self._copy(item)
                for item in sorted(
                    self._memory_reflections.values(),
                    key=lambda item: (item.created_at, item.id),
                )
                if item.tenant_id == tenant_id
            )

    def list_memories(self, tenant_id: str) -> tuple[MemoryRecord, ...]:
        with self._lock:
            return tuple(
                self._copy(item)
                for item in self._memories.values()
                if item.tenant_id == tenant_id
            )
