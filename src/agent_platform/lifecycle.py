from __future__ import annotations

from .domain import (
    GateSignatureDecision,
    LifecycleEvent,
    LifecycleGateDecision,
    LifecycleGateSignature,
    LifecycleReworkRequest,
    LifecycleRun,
    LifecycleRunCreate,
    LifecycleRunStatus,
    LifecycleStageRun,
    LifecycleStageStatus,
    LifecycleWorkstreamComplete,
    LifecycleWorkstreamExecutionStatus,
    LifecycleWorkstreamRun,
    LifecycleWorkstreamStatus,
    LifecycleWorkstreamTaskPacket,
    OperatingMode,
    new_id,
    utc_now,
)
from .errors import ConflictError, InvalidTransitionError, PolicyViolationError
from .project_isolation import assert_project_access, assert_same_project
from .store import InMemoryStore


class LifecycleService:
    """Deterministic durable execution of the regulated 15-stage lifecycle."""

    def __init__(self, store: InMemoryStore, operating_mode: OperatingMode) -> None:
        self._store = store
        self._operating_mode = operating_mode

    def create(
        self,
        tenant_id: str,
        request: LifecycleRunCreate,
        actor_id: str,
    ) -> LifecycleRun:
        assert_project_access(request.project_id)
        definition = self._store.get_lifecycle_definition()
        ordered = tuple(sorted(definition.stages, key=lambda item: item.code))
        if not ordered or ordered[0].code != "00":
            raise PolicyViolationError("regulated lifecycle must start at stage 00")
        if request.task_id is not None:
            task = self._store.get_task(tenant_id, request.task_id)
            assert_same_project(request.project_id, task.project_id)
        if request.graph_run_id is not None:
            graph = self._store.get_graph_run(tenant_id, request.graph_run_id)
            assert_same_project(request.project_id, graph.project_id)
            if request.task_id is not None and graph.task_id != request.task_id:
                raise PolicyViolationError("lifecycle Graph and Task binding mismatch")
        now = utc_now()
        stages = tuple(
            LifecycleStageRun(
                code=stage.code,
                name=stage.name,
                status=(
                    LifecycleStageStatus.ACTIVE
                    if stage.code == "00"
                    else LifecycleStageStatus.PENDING
                ),
                accountable_role_ids=stage.accountable_role_ids,
                responsible_role_ids=stage.responsible_role_ids,
                required_evidence=stage.required_evidence,
                next_stage_codes=stage.next_stage_codes,
                return_stage_codes=stage.return_stage_codes,
                continuous_stage=stage.continuous_stage,
                workstreams=tuple(
                    LifecycleWorkstreamRun(
                        id=f"{stage.code}-ws-{index:02d}",
                        name=workstream.name,
                        description=workstream.description,
                        eligible_role_ids=stage.responsible_role_ids,
                    )
                    for index, workstream in enumerate(stage.workstreams, start=1)
                ),
                activated_at=now if stage.code == "00" else None,
            )
            for stage in ordered
        )
        run = LifecycleRun(
            id=new_id("lifecycle"),
            tenant_id=tenant_id,
            project_id=request.project_id,
            objective=request.objective,
            operating_mode=self._operating_mode,
            lifecycle_definition_id=definition.id,
            lifecycle_definition_version=definition.version,
            lifecycle_source_sha256=definition.source_sha256,
            task_id=request.task_id,
            graph_run_id=request.graph_run_id,
            current_stage_code="00",
            stages=stages,
            created_by_actor_id=actor_id,
            created_at=now,
            updated_at=now,
        )
        saved, _ = self._store.create_lifecycle_run_with_event(
            run,
            event_type="lifecycle.run_created",
            actor_id=actor_id,
            actor_role_id=None,
            payload={
                "project_id": request.project_id,
                "operating_mode": self._operating_mode,
                "definition_id": definition.id,
                "definition_version": definition.version,
                "source_sha256": definition.source_sha256,
                "stage_count": len(stages),
                "initial_stage_code": "00",
                "initial_stage_revision": 1,
            },
        )
        return saved

    def get(self, tenant_id: str, run_id: str) -> LifecycleRun:
        return self._store.get_lifecycle_run(tenant_id, run_id)

    def list(
        self,
        tenant_id: str,
        *,
        project_id: str | None = None,
    ) -> tuple[LifecycleRun, ...]:
        return self._store.list_lifecycle_runs(tenant_id, project_id=project_id)

    def events(self, tenant_id: str, run_id: str) -> tuple[LifecycleEvent, ...]:
        return self._store.list_lifecycle_events(tenant_id, run_id)

    def signatures(
        self, tenant_id: str, run_id: str
    ) -> tuple[LifecycleGateSignature, ...]:
        return self._store.list_lifecycle_signatures(tenant_id, run_id)

    def assign_workstream(
        self,
        tenant_id: str,
        run_id: str,
        *,
        packet: LifecycleWorkstreamTaskPacket,
        task_id: str,
        agent_instance_id: str,
        work_item_idempotency_key: str,
        expected_version: int,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        self._require_version(current, expected_version)
        self._ensure_run_mutable(current)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(
            current,
            stage,
            packet.stage_code,
            packet.stage_revision,
        )
        if stage.status not in {
            LifecycleStageStatus.ACTIVE,
            LifecycleStageStatus.WAITING_JOIN,
        }:
            raise InvalidTransitionError(
                f"workstreams cannot be assigned while stage is {stage.status}"
            )
        workstream_index = self._workstream_index(stage, packet.workstream_id)
        workstream = stage.workstreams[workstream_index]
        if workstream.status == LifecycleWorkstreamStatus.COMPLETED:
            raise ConflictError(f"workstream is already completed: {workstream.id}")
        if workstream.execution_status in {
            LifecycleWorkstreamExecutionStatus.QUEUED,
            LifecycleWorkstreamExecutionStatus.RUNNING,
        }:
            raise ConflictError(
                "manual workstream submission cannot race an active automated execution"
            )
        if workstream.execution_status not in {
            LifecycleWorkstreamExecutionStatus.UNASSIGNED,
            LifecycleWorkstreamExecutionStatus.FAILED,
        }:
            raise ConflictError(
                f"workstream already has active execution: {workstream.execution_status}"
            )
        if packet.lifecycle_run_id != run_id or packet.project_id != current.project_id:
            raise PolicyViolationError("Lifecycle TaskPacket does not belong to this run")
        if packet.assigned_role_id not in stage.responsible_role_ids:
            raise PolicyViolationError(
                f"assigned role is not responsible for stage: {packet.assigned_role_id}"
            )
        if packet.assigned_role_id not in workstream.eligible_role_ids:
            raise PolicyViolationError(
                f"assigned role is not eligible for workstream: {packet.assigned_role_id}"
            )
        if packet.execution_attempt != workstream.execution_attempt + 1:
            raise ConflictError("Lifecycle TaskPacket execution attempt is stale")
        now = utc_now()
        assigned = workstream.model_copy(
            update={
                "status": LifecycleWorkstreamStatus.PENDING,
                "execution_status": LifecycleWorkstreamExecutionStatus.QUEUED,
                "execution_attempt": packet.execution_attempt,
                "assigned_role_id": packet.assigned_role_id,
                "task_packet": packet,
                "task_id": task_id,
                "agent_instance_id": agent_instance_id,
                "work_item_id": None,
                "work_item_idempotency_key": work_item_idempotency_key,
                "harness_run_id": None,
                "execution_error": None,
                "submitted_by_actor_id": None,
                "submitted_by_role_id": None,
                "summary": None,
                "evidence_refs": (),
                "updated_at": now,
            }
        )
        updated_stage = stage.model_copy(
            update={
                "workstreams": self._replace(
                    stage.workstreams,
                    workstream_index,
                    assigned,
                )
            }
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.workstream_assignment_planned",
            actor_id=actor_id,
            actor_role_id=packet.assigned_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "execution_attempt": packet.execution_attempt,
                "assigned_role_id": packet.assigned_role_id,
                "agent_instance_id": agent_instance_id,
                "task_id": task_id,
                "work_item_idempotency_key": work_item_idempotency_key,
                "task_packet": packet.model_dump(mode="json"),
            },
        )
        return saved

    def bind_work_item(
        self,
        tenant_id: str,
        run_id: str,
        *,
        stage_code: str,
        stage_revision: int,
        workstream_id: str,
        work_item_id: str,
        work_item_idempotency_key: str,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(current, stage, stage_code, stage_revision)
        workstream_index = self._workstream_index(stage, workstream_id)
        workstream = stage.workstreams[workstream_index]
        if workstream.work_item_id == work_item_id:
            return current
        if (
            workstream.execution_status != LifecycleWorkstreamExecutionStatus.QUEUED
            or workstream.work_item_idempotency_key != work_item_idempotency_key
        ):
            raise ConflictError("work item does not match the queued workstream assignment")
        now = utc_now()
        bound = workstream.model_copy(
            update={"work_item_id": work_item_id, "updated_at": now}
        )
        updated_stage = stage.model_copy(
            update={
                "workstreams": self._replace(
                    stage.workstreams,
                    workstream_index,
                    bound,
                )
            }
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.workstream_queued",
            actor_id=actor_id,
            actor_role_id=workstream.assigned_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "work_item_id": work_item_id,
                "work_item_idempotency_key": work_item_idempotency_key,
                "execution_attempt": workstream.execution_attempt,
            },
        )
        return saved

    def start_automated_workstream(
        self,
        tenant_id: str,
        run_id: str,
        *,
        stage_code: str,
        stage_revision: int,
        workstream_id: str,
        work_item_id: str,
        worker_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(current, stage, stage_code, stage_revision)
        workstream_index = self._workstream_index(stage, workstream_id)
        workstream = stage.workstreams[workstream_index]
        if (
            workstream.execution_status == LifecycleWorkstreamExecutionStatus.RUNNING
            and workstream.work_item_id == work_item_id
        ):
            return current
        if (
            workstream.execution_status != LifecycleWorkstreamExecutionStatus.QUEUED
            or workstream.work_item_id != work_item_id
        ):
            raise InvalidTransitionError(
                "workstream is not queued for this work item"
            )
        now = utc_now()
        running = workstream.model_copy(
            update={
                "execution_status": LifecycleWorkstreamExecutionStatus.RUNNING,
                "updated_at": now,
            }
        )
        updated_stage = stage.model_copy(
            update={
                "workstreams": self._replace(
                    stage.workstreams,
                    workstream_index,
                    running,
                )
            }
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.workstream_started",
            actor_id=worker_id,
            actor_role_id=workstream.assigned_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "work_item_id": work_item_id,
                "agent_instance_id": workstream.agent_instance_id,
                "task_id": workstream.task_id,
            },
        )
        return saved

    def complete_automated_workstream(
        self,
        tenant_id: str,
        run_id: str,
        *,
        stage_code: str,
        stage_revision: int,
        workstream_id: str,
        work_item_id: str,
        harness_run_id: str,
        summary: str,
        evidence_refs: tuple[str, ...],
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        self._ensure_run_mutable(current)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(current, stage, stage_code, stage_revision)
        workstream_index = self._workstream_index(stage, workstream_id)
        workstream = stage.workstreams[workstream_index]
        if (
            workstream.status == LifecycleWorkstreamStatus.COMPLETED
            and workstream.harness_run_id == harness_run_id
            and workstream.work_item_id == work_item_id
        ):
            return current
        if workstream.execution_status not in {
            LifecycleWorkstreamExecutionStatus.QUEUED,
            LifecycleWorkstreamExecutionStatus.RUNNING,
            LifecycleWorkstreamExecutionStatus.WAITING_MODEL,
        }:
            raise InvalidTransitionError(
                f"workstream execution cannot complete from {workstream.execution_status}"
            )
        if workstream.work_item_id != work_item_id:
            raise ConflictError("workstream completion has a different work item")
        if not evidence_refs:
            raise PolicyViolationError(
                "automated workstream completion requires accepted evidence"
            )
        now = utc_now()
        completed = workstream.model_copy(
            update={
                "status": LifecycleWorkstreamStatus.COMPLETED,
                "execution_status": LifecycleWorkstreamExecutionStatus.SUCCEEDED,
                "harness_run_id": harness_run_id,
                "execution_error": None,
                "submitted_by_actor_id": workstream.agent_instance_id,
                "submitted_by_role_id": workstream.assigned_role_id,
                "summary": summary,
                "evidence_refs": tuple(dict.fromkeys(evidence_refs)),
                "updated_at": now,
            }
        )
        workstreams = self._replace(
            stage.workstreams,
            workstream_index,
            completed,
        )
        joined = all(
            item.status == LifecycleWorkstreamStatus.COMPLETED for item in workstreams
        )
        updated_stage = stage.model_copy(
            update={
                "workstreams": workstreams,
                "status": (
                    LifecycleStageStatus.WAITING_GATE
                    if joined
                    else LifecycleStageStatus.WAITING_JOIN
                ),
                "joined_at": now if joined else None,
            }
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "status": (
                    LifecycleRunStatus.WAITING_GATE
                    if joined
                    else (
                        LifecycleRunStatus.REWORK
                        if current.status == LifecycleRunStatus.REWORK
                        else LifecycleRunStatus.RUNNING
                    )
                ),
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.workstream_completed",
            actor_id=workstream.agent_instance_id or "lifecycle-agent",
            actor_role_id=workstream.assigned_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "work_item_id": work_item_id,
                "harness_run_id": harness_run_id,
                "agent_instance_id": workstream.agent_instance_id,
                "assigned_role_id": workstream.assigned_role_id,
                "execution_attempt": workstream.execution_attempt,
                "summary": summary,
                "evidence_refs": evidence_refs,
                "join_completed": joined,
                "remaining_workstream_ids": tuple(
                    item.id
                    for item in workstreams
                    if item.status != LifecycleWorkstreamStatus.COMPLETED
                ),
            },
        )
        return saved

    def wait_automated_workstream_for_model(
        self,
        tenant_id: str,
        run_id: str,
        *,
        stage_code: str,
        stage_revision: int,
        workstream_id: str,
        work_item_id: str,
        harness_run_id: str,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        self._ensure_run_mutable(current)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(current, stage, stage_code, stage_revision)
        workstream_index = self._workstream_index(stage, workstream_id)
        workstream = stage.workstreams[workstream_index]
        if (
            workstream.execution_status
            == LifecycleWorkstreamExecutionStatus.WAITING_MODEL
            and workstream.work_item_id == work_item_id
            and workstream.harness_run_id == harness_run_id
        ):
            return current
        if (
            workstream.execution_status != LifecycleWorkstreamExecutionStatus.RUNNING
            or workstream.work_item_id != work_item_id
        ):
            raise InvalidTransitionError(
                "workstream cannot wait for a model from its current execution state"
            )
        now = utc_now()
        waiting = workstream.model_copy(
            update={
                "execution_status": LifecycleWorkstreamExecutionStatus.WAITING_MODEL,
                "harness_run_id": harness_run_id,
                "execution_error": None,
                "updated_at": now,
            }
        )
        updated_stage = stage.model_copy(
            update={
                "status": LifecycleStageStatus.WAITING_JOIN,
                "workstreams": self._replace(
                    stage.workstreams,
                    workstream_index,
                    waiting,
                ),
            }
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.workstream_waiting_model",
            actor_id=actor_id,
            actor_role_id=workstream.assigned_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "work_item_id": work_item_id,
                "harness_run_id": harness_run_id,
            },
        )
        return saved

    def fail_automated_workstream(
        self,
        tenant_id: str,
        run_id: str,
        *,
        stage_code: str,
        stage_revision: int,
        workstream_id: str,
        work_item_id: str,
        error: str,
        harness_run_id: str | None,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(current, stage, stage_code, stage_revision)
        workstream_index = self._workstream_index(stage, workstream_id)
        workstream = stage.workstreams[workstream_index]
        if workstream.work_item_id != work_item_id:
            raise ConflictError("failed work item does not match workstream assignment")
        now = utc_now()
        failed = workstream.model_copy(
            update={
                "status": LifecycleWorkstreamStatus.BLOCKED,
                "execution_status": LifecycleWorkstreamExecutionStatus.FAILED,
                "harness_run_id": harness_run_id,
                "execution_error": error[:4000],
                "summary": error[:3000],
                "evidence_refs": (
                    (f"harness://{harness_run_id}",) if harness_run_id else ()
                ),
                "updated_at": now,
            }
        )
        updated_stage = stage.model_copy(
            update={
                "status": LifecycleStageStatus.WAITING_JOIN,
                "workstreams": self._replace(
                    stage.workstreams,
                    workstream_index,
                    failed,
                ),
            }
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.workstream_failed",
            actor_id=actor_id,
            actor_role_id=workstream.assigned_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "work_item_id": work_item_id,
                "harness_run_id": harness_run_id,
                "execution_attempt": workstream.execution_attempt,
                "error": error[:4000],
            },
        )
        return saved

    def submit_workstream(
        self,
        tenant_id: str,
        run_id: str,
        request: LifecycleWorkstreamComplete,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        self._require_version(current, request.expected_version)
        self._ensure_run_mutable(current)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(
            current,
            stage,
            request.stage_code,
            request.stage_revision,
        )
        if stage.status not in {
            LifecycleStageStatus.ACTIVE,
            LifecycleStageStatus.WAITING_JOIN,
        }:
            raise InvalidTransitionError(
                f"workstreams cannot be submitted while stage is {stage.status}"
            )
        if request.responsible_role_id not in stage.responsible_role_ids:
            raise PolicyViolationError(
                "workstream role is not responsible for the current stage: "
                f"{request.responsible_role_id}"
            )
        workstream_index = self._workstream_index(stage, request.workstream_id)
        workstream = stage.workstreams[workstream_index]
        if request.responsible_role_id not in workstream.eligible_role_ids:
            raise PolicyViolationError(
                f"role is not eligible for workstream: {request.responsible_role_id}"
            )
        if workstream.status == LifecycleWorkstreamStatus.COMPLETED:
            raise ConflictError(f"workstream is already completed: {workstream.id}")
        if request.agent_instance_id is not None:
            instance = self._store.get_instance(tenant_id, request.agent_instance_id)
            if instance.role_id != request.responsible_role_id:
                raise PolicyViolationError(
                    "Agent instance role does not match workstream role"
                )
            if instance.project_id not in {None, current.project_id}:
                raise PolicyViolationError(
                    "Agent instance project does not match lifecycle project"
                )
            if (
                self._operating_mode != OperatingMode.SOLO_OPERATOR
                and actor_id != instance.id
            ):
                raise PolicyViolationError(
                    "team and regulated Agent submissions require the Agent instance identity"
                )
        now = utc_now()
        updated_workstream = workstream.model_copy(
            update={
                "status": request.status,
                "execution_status": (
                    LifecycleWorkstreamExecutionStatus.SUCCEEDED
                    if request.status == LifecycleWorkstreamStatus.COMPLETED
                    else LifecycleWorkstreamExecutionStatus.FAILED
                ),
                "assigned_role_id": request.responsible_role_id,
                "execution_error": (
                    None
                    if request.status == LifecycleWorkstreamStatus.COMPLETED
                    else request.summary
                ),
                "submitted_by_actor_id": actor_id,
                "submitted_by_role_id": request.responsible_role_id,
                "agent_instance_id": request.agent_instance_id,
                "summary": request.summary,
                "evidence_refs": request.evidence_refs,
                "updated_at": now,
            }
        )
        workstreams = self._replace(stage.workstreams, workstream_index, updated_workstream)
        joined = all(
            item.status == LifecycleWorkstreamStatus.COMPLETED for item in workstreams
        )
        stage_status = (
            LifecycleStageStatus.WAITING_GATE
            if joined
            else LifecycleStageStatus.WAITING_JOIN
        )
        updated_stage = stage.model_copy(
            update={
                "workstreams": workstreams,
                "status": stage_status,
                "joined_at": now if joined else None,
            }
        )
        run_status = (
            LifecycleRunStatus.WAITING_GATE
            if joined
            else (
                LifecycleRunStatus.REWORK
                if current.status == LifecycleRunStatus.REWORK
                else LifecycleRunStatus.RUNNING
            )
        )
        updated = current.model_copy(
            update={
                "stages": self._replace(current.stages, stage_index, updated_stage),
                "status": run_status,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type=(
                "lifecycle.workstream_completed"
                if request.status == LifecycleWorkstreamStatus.COMPLETED
                else "lifecycle.workstream_blocked"
            ),
            actor_id=actor_id,
            actor_role_id=request.responsible_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "workstream_id": workstream.id,
                "workstream_status": request.status,
                "agent_instance_id": request.agent_instance_id,
                "summary": request.summary,
                "evidence_refs": request.evidence_refs,
                "join_completed": joined,
                "remaining_workstream_ids": tuple(
                    item.id
                    for item in workstreams
                    if item.status != LifecycleWorkstreamStatus.COMPLETED
                ),
            },
        )
        return saved

    def decide_gate(
        self,
        tenant_id: str,
        run_id: str,
        request: LifecycleGateDecision,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        self._require_version(current, request.expected_version)
        self._ensure_run_mutable(current)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(
            current,
            stage,
            request.stage_code,
            request.stage_revision,
        )
        if stage.status != LifecycleStageStatus.WAITING_GATE:
            raise InvalidTransitionError(
                f"gate cannot be signed while stage is {stage.status}"
            )
        if request.signer_role_id not in stage.accountable_role_ids:
            raise PolicyViolationError(
                "gate signer role is not accountable for the current stage: "
                f"{request.signer_role_id}"
            )
        signatures = tuple(
            signature
            for signature in self._store.list_lifecycle_signatures(tenant_id, run_id)
            if signature.stage_code == stage.code
            and signature.stage_revision == stage.revision
        )
        if any(
            signature.signer_role_id == request.signer_role_id
            for signature in signatures
        ):
            raise ConflictError(
                f"accountable role already signed this revision: {request.signer_role_id}"
            )
        if self._operating_mode != OperatingMode.SOLO_OPERATOR:
            submitter_actor_ids = {
                item.submitted_by_actor_id
                for item in stage.workstreams
                if item.submitted_by_actor_id is not None
            }
            if actor_id in submitter_actor_ids:
                raise PolicyViolationError(
                    "team and regulated gate signer must be independent of workstream submitters"
                )
            if any(signature.signer_actor_id == actor_id for signature in signatures):
                raise PolicyViolationError(
                    "team and regulated accountable roles require distinct signer identities"
                )
        if (
            request.decision == GateSignatureDecision.REQUIRE_REWORK
            and request.return_stage_code not in stage.return_stage_codes
        ):
            raise InvalidTransitionError(
                "rework target is not allowed by the current stage: "
                f"{request.return_stage_code}"
            )
        now = utc_now()
        signature = LifecycleGateSignature(
            id=new_id("gatesig"),
            lifecycle_run_id=run_id,
            tenant_id=tenant_id,
            project_id=current.project_id,
            stage_code=stage.code,
            stage_revision=stage.revision,
            signer_actor_id=actor_id,
            signer_role_id=request.signer_role_id,
            decision=request.decision,
            reason=request.reason,
            evidence_refs=request.evidence_refs,
            return_stage_code=request.return_stage_code,
            created_at=now,
        )
        updated_stage = stage.model_copy(
            update={
                "gate_signature_ids": stage.gate_signature_ids + (signature.id,)
            }
        )
        stages = self._replace(current.stages, stage_index, updated_stage)
        status = LifecycleRunStatus.WAITING_GATE
        current_stage_code = current.current_stage_code
        stopped_reason: str | None = None
        transition_payload: dict[str, object] = {}
        if request.decision == GateSignatureDecision.REJECT:
            updated_stage = updated_stage.model_copy(
                update={
                    "status": LifecycleStageStatus.REJECTED,
                    "gate_completed_at": now,
                }
            )
            stages = self._replace(stages, stage_index, updated_stage)
            status = LifecycleRunStatus.STOPPED
            stopped_reason = request.reason
        elif request.decision == GateSignatureDecision.REQUIRE_REWORK:
            assert request.return_stage_code is not None
            stages, current_stage_code, transition_payload = self._reset_for_rework(
                stages,
                current_stage_index=stage_index,
                target_stage_code=request.return_stage_code,
                now=now,
            )
            status = LifecycleRunStatus.REWORK
        else:
            approved_roles = {
                item.signer_role_id
                for item in signatures
                if item.decision == GateSignatureDecision.APPROVE
            }
            approved_roles.add(request.signer_role_id)
            remaining_roles = tuple(
                role_id
                for role_id in stage.accountable_role_ids
                if role_id not in approved_roles
            )
            transition_payload["remaining_accountable_role_ids"] = remaining_roles
            if not remaining_roles:
                updated_stage = updated_stage.model_copy(
                    update={
                        "status": LifecycleStageStatus.APPROVED,
                        "gate_completed_at": now,
                    }
                )
                stages = self._replace(stages, stage_index, updated_stage)
                if stage.continuous_stage:
                    status = LifecycleRunStatus.OPERATIONAL
                    transition_payload["operational"] = True
                else:
                    next_code = self._next_stage_code(stage)
                    next_index = self._stage_index(stages, next_code)
                    next_stage = stages[next_index]
                    activated = next_stage.model_copy(
                        update={
                            "status": LifecycleStageStatus.ACTIVE,
                            "activated_at": now,
                        }
                    )
                    stages = self._replace(stages, next_index, activated)
                    current_stage_code = next_code
                    status = LifecycleRunStatus.RUNNING
                    transition_payload["next_stage_code"] = next_code
                    transition_payload["next_stage_revision"] = activated.revision
        updated = current.model_copy(
            update={
                "stages": stages,
                "status": status,
                "current_stage_code": current_stage_code,
                "version": current.version + 1,
                "updated_at": now,
                "stopped_reason": stopped_reason,
            }
        )
        saved, _, _ = self._store.save_lifecycle_run_with_signature_and_event(
            updated,
            signature,
            expected_version=current.version,
            event_type="lifecycle.gate_signed",
            payload={
                "signature_id": signature.id,
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "signer_role_id": request.signer_role_id,
                "decision": request.decision,
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
                "return_stage_code": request.return_stage_code,
                "resulting_run_status": status,
                **transition_payload,
            },
        )
        return saved

    def request_rework(
        self,
        tenant_id: str,
        run_id: str,
        request: LifecycleReworkRequest,
        actor_id: str,
    ) -> LifecycleRun:
        current = self._store.get_lifecycle_run(tenant_id, run_id)
        self._require_version(current, request.expected_version)
        self._ensure_run_mutable(current)
        stage_index, stage = self._current_stage(current)
        self._require_stage_revision(
            current,
            stage,
            request.stage_code,
            request.stage_revision,
        )
        if request.requested_by_role_id not in stage.accountable_role_ids:
            raise PolicyViolationError(
                "rework requester role is not accountable for the current stage"
            )
        if request.target_stage_code not in stage.return_stage_codes:
            raise InvalidTransitionError(
                "rework target is not allowed by the current stage: "
                f"{request.target_stage_code}"
            )
        now = utc_now()
        stages, target_code, transition_payload = self._reset_for_rework(
            current.stages,
            current_stage_index=stage_index,
            target_stage_code=request.target_stage_code,
            now=now,
        )
        updated = current.model_copy(
            update={
                "stages": stages,
                "status": LifecycleRunStatus.REWORK,
                "current_stage_code": target_code,
                "version": current.version + 1,
                "updated_at": now,
                "stopped_reason": None,
            }
        )
        saved, _ = self._store.save_lifecycle_run_with_event(
            updated,
            expected_version=current.version,
            event_type="lifecycle.rework_requested",
            actor_id=actor_id,
            actor_role_id=request.requested_by_role_id,
            payload={
                "stage_code": stage.code,
                "stage_revision": stage.revision,
                "target_stage_code": request.target_stage_code,
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
                **transition_payload,
            },
        )
        return saved

    @staticmethod
    def _require_version(run: LifecycleRun, expected_version: int) -> None:
        if run.version != expected_version:
            raise ConflictError(
                "lifecycle run version changed: "
                f"expected {expected_version}, actual {run.version}"
            )

    @staticmethod
    def _ensure_run_mutable(run: LifecycleRun) -> None:
        if run.status == LifecycleRunStatus.STOPPED:
            raise InvalidTransitionError("stopped lifecycle run cannot be changed")

    @staticmethod
    def _current_stage(run: LifecycleRun) -> tuple[int, LifecycleStageRun]:
        index = LifecycleService._stage_index(run.stages, run.current_stage_code)
        return index, run.stages[index]

    @staticmethod
    def _require_stage_revision(
        run: LifecycleRun,
        stage: LifecycleStageRun,
        stage_code: str,
        stage_revision: int,
    ) -> None:
        if stage_code != run.current_stage_code:
            raise InvalidTransitionError(
                f"lifecycle action must target current stage {run.current_stage_code}"
            )
        if stage.revision != stage_revision:
            raise ConflictError(
                "lifecycle stage revision changed: "
                f"expected {stage_revision}, actual {stage.revision}"
            )

    @staticmethod
    def _stage_index(stages: tuple[LifecycleStageRun, ...], code: str) -> int:
        for index, stage in enumerate(stages):
            if stage.code == code:
                return index
        raise InvalidTransitionError(f"lifecycle stage is unavailable: {code}")

    @staticmethod
    def _workstream_index(stage: LifecycleStageRun, workstream_id: str) -> int:
        for index, workstream in enumerate(stage.workstreams):
            if workstream.id == workstream_id:
                return index
        raise InvalidTransitionError(
            f"workstream is not part of current stage: {workstream_id}"
        )

    @staticmethod
    def _next_stage_code(stage: LifecycleStageRun) -> str:
        if len(stage.next_stage_codes) != 1:
            raise PolicyViolationError(
                "non-continuous lifecycle stage must define exactly one next stage"
            )
        return stage.next_stage_codes[0]

    @staticmethod
    def _replace[T](values: tuple[T, ...], index: int, value: T) -> tuple[T, ...]:
        return values[:index] + (value,) + values[index + 1 :]

    def _reset_for_rework(
        self,
        stages: tuple[LifecycleStageRun, ...],
        *,
        current_stage_index: int,
        target_stage_code: str,
        now,
    ) -> tuple[tuple[LifecycleStageRun, ...], str, dict[str, object]]:
        target_index = self._stage_index(stages, target_stage_code)
        if target_index >= current_stage_index:
            raise InvalidTransitionError(
                "rework target must precede the current lifecycle stage"
            )
        revisions: dict[str, dict[str, int]] = {}
        updated = list(stages)
        for index in range(target_index, current_stage_index + 1):
            stage = stages[index]
            revision = stage.revision + 1
            revisions[stage.code] = {
                "from_revision": stage.revision,
                "to_revision": revision,
            }
            workstreams = tuple(
                item.model_copy(
                    update={
                        "status": LifecycleWorkstreamStatus.PENDING,
                        "execution_status": LifecycleWorkstreamExecutionStatus.UNASSIGNED,
                        "execution_attempt": 0,
                        "assigned_role_id": None,
                        "task_packet": None,
                        "task_id": None,
                        "work_item_id": None,
                        "work_item_idempotency_key": None,
                        "harness_run_id": None,
                        "execution_error": None,
                        "submitted_by_actor_id": None,
                        "submitted_by_role_id": None,
                        "agent_instance_id": None,
                        "summary": None,
                        "evidence_refs": (),
                        "updated_at": None,
                    }
                )
                for item in stage.workstreams
            )
            updated[index] = stage.model_copy(
                update={
                    "revision": revision,
                    "status": (
                        LifecycleStageStatus.ACTIVE
                        if index == target_index
                        else LifecycleStageStatus.PENDING
                    ),
                    "workstreams": workstreams,
                    "gate_signature_ids": (),
                    "activated_at": now if index == target_index else None,
                    "joined_at": None,
                    "gate_completed_at": None,
                }
            )
        return (
            tuple(updated),
            target_stage_code,
            {
                "rework_required_stage_code": stages[current_stage_index].code,
                "rework_required_stage_revision": stages[current_stage_index].revision,
                "reset_stage_revisions": revisions,
            },
        )
