from __future__ import annotations

import contextlib
import hashlib
import time

from .domain import (
    AgentInstance,
    AgentInstanceCreate,
    HarnessRunStatus,
    LifecycleDispatchRequest,
    LifecycleDispatchResult,
    LifecycleRun,
    LifecycleStageStatus,
    LifecycleWorkstreamExecutionStatus,
    LifecycleWorkstreamTaskPacket,
    LifecycleWorkstreamWorkPayload,
    TaskBudget,
    TaskCreate,
    TaskStatus,
    TaskTransition,
    WorkItem,
    WorkItemCreate,
    WorkItemType,
)
from .errors import (
    ConflictError,
    InvalidTransitionError,
    NotFoundError,
    PersistenceError,
    PolicyViolationError,
)
from .harness import HarnessService
from .lifecycle import LifecycleService
from .services import RegistryService, TaskService
from .store import InMemoryStore
from .work_queue import WorkQueueBackend


class LifecycleAutomationService:
    """Assign and execute lifecycle Workstreams through governed Agent Harnesses."""

    _CONCURRENCY_RETRY_LIMIT = 16

    def __init__(
        self,
        store: InMemoryStore,
        queue: WorkQueueBackend,
        tasks: TaskService,
        registry: RegistryService,
        lifecycle: LifecycleService,
        harness: HarnessService,
    ) -> None:
        self._store = store
        self._queue = queue
        self._tasks = tasks
        self._registry = registry
        self._lifecycle = lifecycle
        self._harness = harness

    def dispatch(
        self,
        tenant_id: str,
        run_id: str,
        request: LifecycleDispatchRequest,
        actor_id: str,
    ) -> LifecycleDispatchResult:
        initial = self._lifecycle.get(tenant_id, run_id)
        if initial.version != request.expected_version:
            raise ConflictError(
                "lifecycle run version changed: "
                f"expected {request.expected_version}, actual {initial.version}"
            )
        stage = self._current_stage(initial)
        if stage.status not in {
            LifecycleStageStatus.ACTIVE,
            LifecycleStageStatus.WAITING_JOIN,
        }:
            raise InvalidTransitionError(
                f"lifecycle stage cannot dispatch workstreams from {stage.status}"
            )
        known_ids = {item.id for item in stage.workstreams}
        selected_ids = request.workstream_ids or tuple(
            item.id for item in stage.workstreams if item.status.value != "completed"
        )
        unknown = tuple(item for item in selected_ids if item not in known_ids)
        if unknown:
            raise InvalidTransitionError(
                f"dispatch requested unknown workstreams: {unknown}"
            )
        work_items: list[WorkItem] = []
        for workstream_id in selected_ids:
            current = self._lifecycle.get(tenant_id, run_id)
            current_stage = self._current_stage(current)
            if current_stage.code != stage.code or current_stage.revision != stage.revision:
                raise ConflictError("lifecycle stage changed during workstream dispatch")
            workstream_index, workstream = self._workstream(current, workstream_id)
            if workstream.status.value == "completed":
                continue
            if workstream.execution_status in {
                LifecycleWorkstreamExecutionStatus.QUEUED,
                LifecycleWorkstreamExecutionStatus.RUNNING,
                LifecycleWorkstreamExecutionStatus.WAITING_MODEL,
            }:
                work_items.append(
                    self._recover_or_create_queue_item(
                        tenant_id,
                        current,
                        workstream,
                        request.max_attempts,
                        actor_id,
                    )
                )
                continue
            role_id = current_stage.responsible_role_ids[
                workstream_index % len(current_stage.responsible_role_ids)
            ]
            role = self._store.get_role(role_id)
            if role.agent_template_id is None:
                raise PolicyViolationError(
                    f"responsible role has no Agent Template: {role_id}"
                )
            template = self._store.get_template(role.agent_template_id)
            if template.reviewer_role_id is None or template.reviewer_role_id == role_id:
                raise PolicyViolationError(
                    f"responsible Agent lacks an independent reviewer: {template.id}"
                )
            attempt = workstream.execution_attempt + 1
            execution_key = self._execution_key(
                run_id,
                current_stage.code,
                current_stage.revision,
                workstream.id,
                attempt,
            )
            packet = LifecycleWorkstreamTaskPacket(
                lifecycle_run_id=run_id,
                project_id=current.project_id,
                lifecycle_objective=current.objective,
                stage_code=current_stage.code,
                stage_revision=current_stage.revision,
                stage_name=current_stage.name,
                workstream_id=workstream.id,
                workstream_name=workstream.name,
                workstream_description=workstream.description,
                assigned_role_id=role_id,
                accountable_role_ids=current_stage.accountable_role_ids,
                required_evidence=current_stage.required_evidence,
                reviewer_role_id=template.reviewer_role_id,
                execution_attempt=attempt,
            )
            digest = hashlib.sha256(execution_key.encode("utf-8")).hexdigest()
            agent_instance_id = f"agent_{digest[:32]}"
            agent = self._ensure_agent_instance(
                tenant_id,
                agent_instance_id,
                template.id,
                current.project_id,
                packet,
            )
            task = self._tasks.create(
                tenant_id,
                TaskCreate(
                    project_id=current.project_id,
                    objective=(
                        f"{current_stage.name} / {workstream.name}: "
                        f"{workstream.description}"
                    ),
                    workflow="regulated_lifecycle_workstream_v1",
                    autonomy_level=template.autonomy_level,
                    requested_role_id=role_id,
                    budget=TaskBudget(
                        max_cost_usd=1,
                        max_duration_seconds=600,
                        max_turns=4,
                    ),
                ),
                actor_id,
                execution_key=execution_key,
            )
            current = self._lifecycle.assign_workstream(
                tenant_id,
                run_id,
                packet=packet,
                task_id=task.id,
                agent_instance_id=agent.id,
                work_item_idempotency_key=execution_key,
                expected_version=current.version,
                actor_id=actor_id,
            )
            payload = LifecycleWorkstreamWorkPayload(
                lifecycle_run_id=run_id,
                stage_code=current_stage.code,
                stage_revision=current_stage.revision,
                workstream_id=workstream.id,
                assigned_role_id=role_id,
                task_id=task.id,
                agent_instance_id=agent.id,
                execution_attempt=attempt,
            )
            item = self._queue.create(
                tenant_id,
                WorkItemCreate(
                    project_id=current.project_id,
                    work_type=WorkItemType.LIFECYCLE_WORKSTREAM,
                    aggregate_id=run_id,
                    payload=payload.model_dump(mode="json"),
                    idempotency_key=execution_key,
                    max_attempts=request.max_attempts,
                ),
            )
            self._lifecycle.bind_work_item(
                tenant_id,
                run_id,
                stage_code=current_stage.code,
                stage_revision=current_stage.revision,
                workstream_id=workstream.id,
                work_item_id=item.id,
                work_item_idempotency_key=execution_key,
                actor_id=actor_id,
            )
            work_items.append(item)
        return LifecycleDispatchResult(
            lifecycle_run=self._lifecycle.get(tenant_id, run_id),
            work_items=tuple(work_items),
        )

    def execute_work_item(
        self,
        tenant_id: str,
        worker_id: str,
        item: WorkItem,
        payload: LifecycleWorkstreamWorkPayload,
    ) -> tuple[str, ...]:
        current = self._lifecycle.get(tenant_id, payload.lifecycle_run_id)
        workstream = self._workstream(current, payload.workstream_id)[1]
        if (
            workstream.status.value == "completed"
            and workstream.work_item_id == item.id
            and workstream.harness_run_id is not None
        ):
            return self._result_refs(current, workstream)
        self._validate_execution_binding(current, workstream, item, payload)
        self._start_with_refresh_retry(
            tenant_id,
            payload,
            item.id,
            worker_id,
        )
        harness_run_id: str | None = None
        try:
            run = self._harness.execute(
                tenant_id,
                self._harness_request(payload, item.id),
                payload.agent_instance_id,
            )
            harness_run_id = run.id
            if run.status == HarnessRunStatus.WAITING_MODEL:
                self._lifecycle.wait_automated_workstream_for_model(
                    tenant_id,
                    payload.lifecycle_run_id,
                    stage_code=payload.stage_code,
                    stage_revision=payload.stage_revision,
                    workstream_id=payload.workstream_id,
                    work_item_id=item.id,
                    harness_run_id=run.id,
                    actor_id=worker_id,
                )
                return (f"harness://{run.id}",)
            if run.status != HarnessRunStatus.COMPLETED:
                raise InvalidTransitionError(
                    f"lifecycle Agent Harness did not complete: {run.status}"
                )
            completed = self._accept_completed_harness(
                tenant_id, run, payload, item.id
            )
            final_workstream = self._workstream(completed, payload.workstream_id)[1]
            return self._result_refs(completed, final_workstream)
        except Exception as error:
            with contextlib.suppress(Exception):
                self._store.refresh()
                self._lifecycle.fail_automated_workstream(
                    tenant_id,
                    payload.lifecycle_run_id,
                    stage_code=payload.stage_code,
                    stage_revision=payload.stage_revision,
                    workstream_id=payload.workstream_id,
                    work_item_id=item.id,
                    error=str(error) or error.__class__.__name__,
                    harness_run_id=harness_run_id,
                    actor_id=worker_id,
                )
            raise

    def settle_harness(
        self,
        tenant_id: str,
        harness_run_id: str,
        actor_id: str,
    ) -> LifecycleRun | None:
        run = self._harness.get(tenant_id, harness_run_id)
        binding = self._find_harness_binding(tenant_id, harness_run_id)
        if binding is None:
            return None
        lifecycle_run, workstream = binding
        packet = workstream.task_packet
        if packet is None or workstream.task_id is None or workstream.agent_instance_id is None:
            raise PolicyViolationError("lifecycle Harness binding is incomplete")
        if workstream.work_item_id is None or workstream.assigned_role_id is None:
            raise PolicyViolationError("lifecycle Harness work item binding is incomplete")
        payload = LifecycleWorkstreamWorkPayload(
            lifecycle_run_id=lifecycle_run.id,
            stage_code=packet.stage_code,
            stage_revision=packet.stage_revision,
            workstream_id=packet.workstream_id,
            assigned_role_id=workstream.assigned_role_id,
            task_id=workstream.task_id,
            agent_instance_id=workstream.agent_instance_id,
            execution_attempt=packet.execution_attempt,
        )
        if run.status == HarnessRunStatus.WAITING_MODEL:
            return lifecycle_run
        if run.status == HarnessRunStatus.COMPLETED:
            return self._accept_completed_harness(
                tenant_id,
                run,
                payload,
                workstream.work_item_id,
            )
        self._store.refresh()
        return self._lifecycle.fail_automated_workstream(
            tenant_id,
            lifecycle_run.id,
            stage_code=packet.stage_code,
            stage_revision=packet.stage_revision,
            workstream_id=packet.workstream_id,
            work_item_id=workstream.work_item_id,
            error=(
                f"lifecycle Agent Harness ended as {run.status}: "
                f"{run.stop_reason or 'no stop reason'}"
            ),
            harness_run_id=run.id,
            actor_id=actor_id,
        )

    def _accept_completed_harness(
        self,
        tenant_id: str,
        run,
        payload: LifecycleWorkstreamWorkPayload,
        work_item_id: str,
    ) -> LifecycleRun:
        summary, evidence_refs = self._verify_harness_evidence(
            tenant_id,
            run,
            payload,
        )
        task = self._tasks.get(tenant_id, payload.task_id)
        if task.status == TaskStatus.REVIEWING:
            self._tasks.transition(
                tenant_id,
                task.id,
                TaskTransition(
                    target_status=TaskStatus.COMPLETED,
                    reason=(
                        "Lifecycle evidence verifier accepted the candidate "
                        "deliverable for gate review"
                    ),
                    actor_id="lifecycle-evidence-verifier",
                ),
            )
        elif task.status != TaskStatus.COMPLETED:
            raise InvalidTransitionError(
                f"lifecycle workstream Task ended in unexpected status: {task.status}"
            )
        return self._complete_with_refresh_retry(
            tenant_id,
            payload,
            work_item_id,
            run.id,
            summary,
            evidence_refs,
        )

    def _find_harness_binding(self, tenant_id: str, harness_run_id: str):
        matches = [
            (run, workstream)
            for run in self._lifecycle.list(tenant_id)
            for stage in run.stages
            for workstream in stage.workstreams
            if workstream.harness_run_id == harness_run_id
        ]
        if len(matches) > 1:
            raise ConflictError("Harness is bound to multiple lifecycle workstreams")
        return matches[0] if matches else None

    def _recover_or_create_queue_item(
        self,
        tenant_id: str,
        run: LifecycleRun,
        workstream,
        max_attempts: int,
        actor_id: str,
    ) -> WorkItem:
        key = workstream.work_item_idempotency_key
        packet = workstream.task_packet
        if (
            key is None
            or packet is None
            or workstream.task_id is None
            or workstream.agent_instance_id is None
            or workstream.assigned_role_id is None
        ):
            raise PolicyViolationError("queued workstream assignment is incomplete")
        item = self._queue.find_by_idempotency_key(tenant_id, key)
        if item is None:
            payload = LifecycleWorkstreamWorkPayload(
                lifecycle_run_id=run.id,
                stage_code=packet.stage_code,
                stage_revision=packet.stage_revision,
                workstream_id=packet.workstream_id,
                assigned_role_id=packet.assigned_role_id,
                task_id=workstream.task_id,
                agent_instance_id=workstream.agent_instance_id,
                execution_attempt=packet.execution_attempt,
            )
            item = self._queue.create(
                tenant_id,
                WorkItemCreate(
                    project_id=run.project_id,
                    work_type=WorkItemType.LIFECYCLE_WORKSTREAM,
                    aggregate_id=run.id,
                    payload=payload.model_dump(mode="json"),
                    idempotency_key=key,
                    max_attempts=max_attempts,
                ),
            )
        if workstream.work_item_id is None:
            self._lifecycle.bind_work_item(
                tenant_id,
                run.id,
                stage_code=packet.stage_code,
                stage_revision=packet.stage_revision,
                workstream_id=packet.workstream_id,
                work_item_id=item.id,
                work_item_idempotency_key=key,
                actor_id=actor_id,
            )
        elif workstream.work_item_id != item.id:
            raise ConflictError("queued workstream resolved a different work item")
        return item

    def _ensure_agent_instance(
        self,
        tenant_id: str,
        instance_id: str,
        template_id: str,
        project_id: str,
        packet: LifecycleWorkstreamTaskPacket,
    ) -> AgentInstance:
        assignment = packet.model_dump_json()
        try:
            existing = self._store.get_instance(tenant_id, instance_id)
        except NotFoundError:
            try:
                return self._registry.create_instance(
                    tenant_id,
                    AgentInstanceCreate(
                        template_id=template_id,
                        project_id=project_id,
                        assignment=assignment,
                    ),
                    instance_id=instance_id,
                )
            except (ConflictError, PersistenceError):
                self._store.refresh()
                existing = self._store.get_instance(tenant_id, instance_id)
        if (
            existing.template_id != template_id
            or existing.project_id != project_id
            or existing.assignment != assignment
        ):
            raise ConflictError("deterministic lifecycle Agent instance was reused")
        return existing

    def _verify_harness_evidence(
        self,
        tenant_id: str,
        run,
        payload: LifecycleWorkstreamWorkPayload,
    ) -> tuple[str, tuple[str, ...]]:
        output = run.final_output
        if not isinstance(output, dict):
            raise PolicyViolationError("lifecycle Harness has no structured final output")
        expected = {
            "lifecycle_run_id": payload.lifecycle_run_id,
            "stage_code": payload.stage_code,
            "stage_revision": payload.stage_revision,
            "workstream_id": payload.workstream_id,
            "role_id": payload.assigned_role_id,
        }
        if any(output.get(key) != value for key, value in expected.items()):
            raise PolicyViolationError("lifecycle Harness output does not match its TaskPacket")
        records = tuple(
            record
            for record in self._harness.tool_executions(tenant_id, run.id)
            if record.tool_id == "record-role-deliverable"
        )
        if len(records) != 1:
            raise PolicyViolationError(
                "lifecycle Harness requires exactly one role deliverable record"
            )
        result = records[0].result
        deliverable = result.get("deliverable") if isinstance(result, dict) else None
        artifact_ref = result.get("artifact_ref") if isinstance(result, dict) else None
        if not isinstance(deliverable, dict) or not isinstance(artifact_ref, str):
            raise PolicyViolationError("role deliverable evidence is invalid")
        if (
            deliverable.get("task_id") != payload.task_id
            or deliverable.get("role_id") != payload.assigned_role_id
            or deliverable.get("lifecycle_stage_code") != payload.stage_code
            or deliverable.get("status") != "candidate_pending_independent_review"
        ):
            raise PolicyViolationError("role deliverable identity evidence is inconsistent")
        reviewer_role_id = output.get("reviewer_role_id")
        if not isinstance(reviewer_role_id, str) or reviewer_role_id == payload.assigned_role_id:
            raise PolicyViolationError("role deliverable lacks an independent reviewer")
        summary = deliverable.get("summary")
        if not isinstance(summary, str) or len(summary) < 10:
            raise PolicyViolationError("role deliverable summary is invalid")
        evidence_refs = tuple(
            dict.fromkeys(
                (
                    f"harness://{run.id}",
                    artifact_ref,
                    *run.evidence_refs,
                    *records[0].evidence_refs,
                )
            )
        )
        if artifact_ref not in evidence_refs or len(evidence_refs) < 2:
            raise PolicyViolationError("role deliverable evidence set is incomplete")
        return summary, evidence_refs

    def _complete_with_refresh_retry(
        self,
        tenant_id: str,
        payload: LifecycleWorkstreamWorkPayload,
        work_item_id: str,
        harness_run_id: str,
        summary: str,
        evidence_refs: tuple[str, ...],
    ) -> LifecycleRun:
        last_error: Exception | None = None
        for attempt in range(self._CONCURRENCY_RETRY_LIMIT):
            self._store.refresh()
            try:
                return self._lifecycle.complete_automated_workstream(
                    tenant_id,
                    payload.lifecycle_run_id,
                    stage_code=payload.stage_code,
                    stage_revision=payload.stage_revision,
                    workstream_id=payload.workstream_id,
                    work_item_id=work_item_id,
                    harness_run_id=harness_run_id,
                    summary=summary,
                    evidence_refs=evidence_refs,
                )
            except (ConflictError, PersistenceError) as error:
                last_error = error
                time.sleep(min(0.005 * (attempt + 1), 0.05))
        assert last_error is not None
        raise last_error

    def _start_with_refresh_retry(
        self,
        tenant_id: str,
        payload: LifecycleWorkstreamWorkPayload,
        work_item_id: str,
        worker_id: str,
    ) -> LifecycleRun:
        last_error: Exception | None = None
        for attempt in range(self._CONCURRENCY_RETRY_LIMIT):
            self._store.refresh()
            try:
                return self._lifecycle.start_automated_workstream(
                    tenant_id,
                    payload.lifecycle_run_id,
                    stage_code=payload.stage_code,
                    stage_revision=payload.stage_revision,
                    workstream_id=payload.workstream_id,
                    work_item_id=work_item_id,
                    worker_id=worker_id,
                )
            except (ConflictError, PersistenceError) as error:
                last_error = error
                time.sleep(min(0.005 * (attempt + 1), 0.05))
        assert last_error is not None
        raise last_error

    @staticmethod
    def _harness_request(payload: LifecycleWorkstreamWorkPayload, execution_key: str):
        from .domain import HarnessRunCreate

        return HarnessRunCreate(
            task_id=payload.task_id,
            agent_instance_id=payload.agent_instance_id,
            execution_key=execution_key,
        )

    @staticmethod
    def _execution_key(
        run_id: str,
        stage_code: str,
        stage_revision: int,
        workstream_id: str,
        attempt: int,
    ) -> str:
        return (
            f"lifecycle:{run_id}:{stage_code}:{stage_revision}:"
            f"{workstream_id}:{attempt}"
        )

    @staticmethod
    def _current_stage(run: LifecycleRun):
        return next(stage for stage in run.stages if stage.code == run.current_stage_code)

    @staticmethod
    def _workstream(run: LifecycleRun, workstream_id: str):
        stage = LifecycleAutomationService._current_stage(run)
        for index, workstream in enumerate(stage.workstreams):
            if workstream.id == workstream_id:
                return index, workstream
        raise InvalidTransitionError(
            f"workstream is not in current lifecycle stage: {workstream_id}"
        )

    @staticmethod
    def _validate_execution_binding(
        run: LifecycleRun,
        workstream,
        item: WorkItem,
        payload: LifecycleWorkstreamWorkPayload,
    ) -> None:
        if run.current_stage_code != payload.stage_code:
            raise InvalidTransitionError("queued lifecycle work belongs to a stale stage")
        stage = LifecycleAutomationService._current_stage(run)
        if stage.revision != payload.stage_revision:
            raise InvalidTransitionError("queued lifecycle work belongs to a stale revision")
        checks = {
            workstream.work_item_id == item.id,
            workstream.task_id == payload.task_id,
            workstream.agent_instance_id == payload.agent_instance_id,
            workstream.assigned_role_id == payload.assigned_role_id,
            workstream.execution_attempt == payload.execution_attempt,
        }
        if False in checks:
            raise PolicyViolationError("queued lifecycle work binding is inconsistent")

    @staticmethod
    def _result_refs(run: LifecycleRun, workstream) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                (
                    f"lifecycle-workstream://{run.id}/{run.current_stage_code}/"
                    f"{workstream.id}/revision/{workstream.task_packet.stage_revision}",
                    f"harness://{workstream.harness_run_id}",
                    *workstream.evidence_refs,
                )
            )
        )
