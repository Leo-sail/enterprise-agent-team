from __future__ import annotations

from .domain import (
    ToolExecutionLedgerEntry,
    ToolExecutionStatus,
    ToolReconciliationDecision,
    ToolReconciliationEvent,
    ToolReconciliationOutcome,
    ToolReconciliationRequest,
    utc_now,
)
from .errors import ConflictError, NotFoundError, PersistenceError, PolicyViolationError
from .store import InMemoryStore
from .tool_gateway import canonical_sha256


class ToolReconciliationService:
    """Human-controlled resolution for uncertain non-idempotent tool outcomes."""

    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def get(self, tenant_id: str, execution_key: str) -> ToolExecutionLedgerEntry:
        entry = self._store.get_tool_execution_ledger(tenant_id, execution_key)
        if entry is None:
            raise NotFoundError(f"tool execution ledger not found: {execution_key}")
        return entry

    def list(
        self,
        tenant_id: str,
        *,
        status: ToolExecutionStatus | None = None,
    ) -> tuple[ToolExecutionLedgerEntry, ...]:
        return self._store.list_tenant_tool_execution_ledger(
            tenant_id,
            status=status,
        )

    def events(
        self, tenant_id: str, execution_key: str
    ) -> tuple[ToolReconciliationEvent, ...]:
        return self._store.list_tool_reconciliation_events(tenant_id, execution_key)

    def reconcile(
        self,
        tenant_id: str,
        execution_key: str,
        request: ToolReconciliationRequest,
        actor_id: str,
    ) -> ToolReconciliationOutcome:
        if request.reconciler_id != actor_id:
            raise PolicyViolationError("reconciler must match X-Actor-ID")
        command_sha256 = canonical_sha256(
            {
                "execution_key": execution_key,
                **request.model_dump(mode="json"),
            }
        )
        for retry in range(2):
            current = self.get(tenant_id, execution_key)
            existing = self._find_existing_event(
                tenant_id,
                execution_key,
                request.reconciliation_key,
            )
            if existing is not None:
                if existing.command_sha256 != command_sha256:
                    raise ConflictError(
                        "reconciliation key was reused for a different decision: "
                        f"{request.reconciliation_key}"
                    )
                return ToolReconciliationOutcome(ledger=current, event=existing)
            if current.idempotent:
                raise PolicyViolationError(
                    "idempotent tool executions cannot enter manual reconciliation"
                )
            if current.status != ToolExecutionStatus.REQUIRES_RECONCILIATION:
                raise PolicyViolationError(
                    "tool execution is not awaiting reconciliation: "
                    f"{execution_key} ({current.status})"
                )
            updated = self._apply_decision(current, request)
            try:
                saved, event, _ = self._store.reconcile_tool_execution_ledger(
                    updated,
                    expected_version=current.version,
                    reconciliation_key=request.reconciliation_key,
                    decision=request.decision,
                    reconciler_id=request.reconciler_id,
                    reason=request.reason,
                    evidence_refs=request.evidence_refs,
                    command_sha256=command_sha256,
                    prior_status=current.status,
                )
                return ToolReconciliationOutcome(ledger=saved, event=event)
            except (ConflictError, PersistenceError):
                if retry:
                    raise
                self._store.refresh()
        raise AssertionError("unreachable reconciliation retry state")

    def _find_existing_event(
        self,
        tenant_id: str,
        execution_key: str,
        reconciliation_key: str,
    ) -> ToolReconciliationEvent | None:
        for event in self.events(tenant_id, execution_key):
            if event.reconciliation_key == reconciliation_key:
                return event
        return None

    @staticmethod
    def _apply_decision(
        current: ToolExecutionLedgerEntry,
        request: ToolReconciliationRequest,
    ) -> ToolExecutionLedgerEntry:
        now = utc_now()
        common = {
            "version": current.version + 1,
            "updated_at": now,
        }
        if request.decision == ToolReconciliationDecision.CONFIRM_COMPLETED:
            result = dict(request.result or {})
            return current.model_copy(
                update={
                    **common,
                    "status": ToolExecutionStatus.COMPLETED,
                    "result": result,
                    "result_sha256": canonical_sha256(result),
                    "error": None,
                    "completed_at": now,
                }
            )
        if request.decision == ToolReconciliationDecision.CONFIRM_NO_EFFECT:
            return current.model_copy(
                update={
                    **common,
                    "status": ToolExecutionStatus.RECONCILED_NO_EFFECT,
                    "result": None,
                    "result_sha256": None,
                    "error": (
                        "reconciliation confirmed no external effect: "
                        f"{request.reason}"
                    )[:4000],
                    "completed_at": None,
                }
            )
        return current.model_copy(
            update={
                **common,
                "status": ToolExecutionStatus.RETRY_AUTHORIZED,
                "result": None,
                "result_sha256": None,
                "error": None,
                "completed_at": None,
            }
        )
