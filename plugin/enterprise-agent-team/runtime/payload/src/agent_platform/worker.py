from __future__ import annotations

import os
import time
from dataclasses import dataclass
from threading import Event, Thread
from typing import Callable, TypeVar

from pydantic import BaseModel, ValidationError

from .delivery_graph import DeliveryGraphService
from .domain import (
    GraphResumeWorkPayload,
    GraphResume,
    GraphRunCreate,
    GraphWorkPayload,
    HarnessRunCreate,
    HarnessWorkPayload,
    LifecycleWorkstreamWorkPayload,
    SandboxWorkPayload,
    WorkClaim,
    WorkComplete,
    WorkFail,
    WorkItem,
    WorkItemStatus,
    WorkItemType,
    WorkHeartbeat,
    WorkerRunRequest,
    WorkerRunResult,
)
from .errors import DomainError, InvalidTransitionError, NotFoundError, PolicyViolationError
from .harness import HarnessService
from .lifecycle_automation import LifecycleAutomationService
from .sandbox import SandboxService
from .settings import Settings
from .work_queue import WorkQueueBackend


SUPPORTED_WORK_TYPES = (
    WorkItemType.HARNESS_RUN,
    WorkItemType.GRAPH_RUN,
    WorkItemType.GRAPH_RESUME,
    WorkItemType.SANDBOX_RUN,
    WorkItemType.LIFECYCLE_WORKSTREAM,
)
PayloadModel = TypeVar("PayloadModel", bound=BaseModel)


@dataclass(frozen=True)
class DispatchResult:
    result_refs: tuple[str, ...]


class _LeaseHeartbeat:
    def __init__(self, heartbeat: Callable[[], object], lease_seconds: int) -> None:
        self._heartbeat = heartbeat
        self._interval = max(1.0, min(30.0, lease_seconds / 3))
        self._stop = Event()
        self.error: Exception | None = None
        self._thread = Thread(target=self._run, name="agent-queue-heartbeat", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=self._interval + 1)

    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self._heartbeat()
            except Exception as error:  # The worker settles the lease deterministically.
                self.error = error
                return


class QueueWorker:
    """Executes claimed work through the governed Harness and Graph services."""

    def __init__(
        self,
        queue: WorkQueueBackend,
        harness: HarnessService,
        graph: DeliveryGraphService,
        refresh_state: Callable[[], None] | None = None,
        *,
        sandbox: SandboxService | None = None,
        lifecycle_automation: LifecycleAutomationService | None = None,
    ) -> None:
        self._queue = queue
        self._harness = harness
        self._graph = graph
        self._sandbox = sandbox
        self._lifecycle_automation = lifecycle_automation
        self._refresh_state = refresh_state or (lambda: None)

    def run_once(self, tenant_id: str, request: WorkerRunRequest) -> WorkerRunResult:
        item = self._queue.claim(
            tenant_id,
            WorkClaim(
                worker_id=request.worker_id,
                supported_types=request.supported_types or SUPPORTED_WORK_TYPES,
                lease_seconds=request.lease_seconds,
            ),
        )
        if item is None:
            return WorkerRunResult(worker_id=request.worker_id, claimed=False)

        heartbeat = _LeaseHeartbeat(
            lambda: self._queue.heartbeat(
                tenant_id,
                item.id,
                WorkHeartbeat(
                    worker_id=request.worker_id,
                    lease_token=item.lease_token or "",
                    extend_seconds=request.lease_seconds,
                ),
            ),
            request.lease_seconds,
        )
        heartbeat.start()
        try:
            self._refresh_state()
            dispatch = self._dispatch(tenant_id, request.worker_id, item)
            heartbeat.stop()
            if heartbeat.error is not None:
                raise PolicyViolationError(f"work lease heartbeat failed: {heartbeat.error}")
            completed = self._queue.complete(
                tenant_id,
                item.id,
                WorkComplete(
                    worker_id=request.worker_id,
                    lease_token=item.lease_token or "",
                    result_refs=dispatch.result_refs,
                ),
            )
            return WorkerRunResult(
                worker_id=request.worker_id,
                claimed=True,
                work_item_id=item.id,
                work_type=item.work_type,
                status=completed.status,
                result_refs=dispatch.result_refs,
            )
        except Exception as error:
            heartbeat.stop()
            failure = self._settle_failure(
                tenant_id,
                request,
                item,
                error,
            )
            return WorkerRunResult(
                worker_id=request.worker_id,
                claimed=True,
                work_item_id=item.id,
                work_type=item.work_type,
                status=failure,
                error=str(error),
            )

    def run_until_idle(
        self,
        tenant_id: str,
        request: WorkerRunRequest,
        *,
        max_items: int = 100,
    ) -> tuple[WorkerRunResult, ...]:
        if max_items < 1 or max_items > 1000:
            raise ValueError("max_items must be between 1 and 1000")
        results: list[WorkerRunResult] = []
        for _ in range(max_items):
            result = self.run_once(tenant_id, request)
            if not result.claimed:
                break
            results.append(result)
        return tuple(results)

    def _dispatch(self, tenant_id: str, worker_id: str, item: WorkItem) -> DispatchResult:
        if item.work_type == WorkItemType.HARNESS_RUN:
            payload = self._validate_payload(HarnessWorkPayload, item)
            run = self._harness.execute(
                tenant_id,
                HarnessRunCreate(
                    task_id=payload.task_id,
                    agent_instance_id=payload.agent_instance_id,
                    execution_key=item.id,
                ),
                worker_id,
            )
            return DispatchResult((f"harness://{run.id}",))
        if item.work_type == WorkItemType.GRAPH_RUN:
            payload = self._validate_payload(GraphWorkPayload, item)
            run = self._graph.start(
                tenant_id,
                GraphRunCreate(
                    task_id=payload.task_id,
                    max_revisions=payload.max_revisions,
                    max_nodes_per_attempt=payload.max_nodes_per_attempt,
                    execution_key=item.id,
                ),
                worker_id,
            )
            return DispatchResult((f"graph://{run.id}",))
        if item.work_type == WorkItemType.GRAPH_RESUME:
            payload = self._validate_payload(GraphResumeWorkPayload, item)
            run = self._graph.resume(
                tenant_id,
                payload.run_id,
                GraphResume(
                    max_nodes_per_attempt=payload.max_nodes_per_attempt,
                    execution_key=item.id,
                ),
                worker_id,
            )
            return DispatchResult((f"graph://{run.id}",))
        if item.work_type == WorkItemType.SANDBOX_RUN:
            if self._sandbox is None:
                raise PolicyViolationError("worker sandbox service is not configured")
            payload = self._validate_payload(SandboxWorkPayload, item)
            run = self._sandbox.execute(tenant_id, payload.run_id, worker_id)
            return DispatchResult((f"sandbox-run://{run.id}",))
        if item.work_type == WorkItemType.LIFECYCLE_WORKSTREAM:
            if self._lifecycle_automation is None:
                raise PolicyViolationError(
                    "worker lifecycle automation service is not configured"
                )
            payload = self._validate_payload(LifecycleWorkstreamWorkPayload, item)
            return DispatchResult(
                self._lifecycle_automation.execute_work_item(
                    tenant_id,
                    worker_id,
                    item,
                    payload,
                )
            )
        raise PolicyViolationError(f"worker does not support work type: {item.work_type}")

    @staticmethod
    def _validate_payload(
        model_type: type[PayloadModel], item: WorkItem
    ) -> PayloadModel:
        try:
            return model_type.model_validate(item.payload)
        except ValidationError as error:
            raise PolicyViolationError(
                f"invalid payload for {item.work_type}: {error}"
            ) from error

    def _settle_failure(
        self,
        tenant_id: str,
        request: WorkerRunRequest,
        item: WorkItem,
        error: Exception,
    ) -> WorkItemStatus | None:
        retryable = not isinstance(
            error,
            (PolicyViolationError, NotFoundError, InvalidTransitionError, ValidationError),
        )
        try:
            failed = self._queue.fail(
                tenant_id,
                item.id,
                WorkFail(
                    worker_id=request.worker_id,
                    lease_token=item.lease_token or "",
                    error=str(error)[:4000] or error.__class__.__name__,
                    retryable=retryable,
                    retry_delay_seconds=request.retry_delay_seconds,
                ),
            )
            return failed.status
        except DomainError:
            return None


def main() -> None:
    from .container import build_container

    tenant_id = os.environ.get("AGENT_PLATFORM_WORKER_TENANT_ID")
    worker_id = os.environ.get("AGENT_PLATFORM_WORKER_ID")
    if not tenant_id or not worker_id:
        raise SystemExit(
            "AGENT_PLATFORM_WORKER_TENANT_ID and AGENT_PLATFORM_WORKER_ID are required"
        )
    poll_seconds = float(os.environ.get("AGENT_PLATFORM_WORKER_POLL_SECONDS", "1"))
    container = build_container(Settings())
    worker = QueueWorker(
        container.queue,
        container.harness,
        container.graph,
        container.store.refresh,
        sandbox=container.sandbox,
        lifecycle_automation=container.lifecycle_automation,
    )
    request = WorkerRunRequest(worker_id=worker_id)
    try:
        while True:
            result = worker.run_once(tenant_id, request)
            if not result.claimed:
                time.sleep(poll_seconds)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
