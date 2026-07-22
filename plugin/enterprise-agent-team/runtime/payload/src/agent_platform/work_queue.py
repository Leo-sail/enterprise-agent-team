from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from threading import RLock
from typing import Any, Protocol
from uuid import uuid4

from .domain import (
    OutboxAck,
    OutboxClaim,
    OutboxClaimResult,
    OutboxMessage,
    OutboxStatus,
    WorkClaim,
    WorkComplete,
    WorkFail,
    WorkHeartbeat,
    WorkItem,
    WorkItemCreate,
    WorkItemStatus,
    WorkItemType,
    new_id,
    utc_now,
)
from .errors import NotFoundError, PersistenceError, PolicyViolationError
from .project_isolation import active_project_id, assert_project_access


def _lease_token(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise PolicyViolationError("queue timestamps must include a timezone")
    return value


def _work_event_payload(item: WorkItem, details: dict[str, Any]) -> dict[str, Any]:
    # Lease tokens are bearer capabilities and must never leave the worker API boundary.
    snapshot = item.model_dump(mode="json", exclude={"lease_token"})
    return {"work_item": snapshot, **details}


class WorkQueueBackend(Protocol):
    @property
    def durability_mode(self) -> str: ...

    def create(self, tenant_id: str, request: WorkItemCreate) -> WorkItem: ...

    def get(self, tenant_id: str, item_id: str) -> WorkItem: ...

    def find_by_idempotency_key(
        self, tenant_id: str, idempotency_key: str
    ) -> WorkItem | None: ...

    def claim(self, tenant_id: str, request: WorkClaim) -> WorkItem | None: ...

    def heartbeat(self, tenant_id: str, item_id: str, request: WorkHeartbeat) -> WorkItem: ...

    def complete(self, tenant_id: str, item_id: str, request: WorkComplete) -> WorkItem: ...

    def fail(self, tenant_id: str, item_id: str, request: WorkFail) -> WorkItem: ...

    def claim_outbox(self, tenant_id: str, request: OutboxClaim) -> OutboxClaimResult: ...

    def ack_outbox(self, tenant_id: str, message_id: str, request: OutboxAck) -> OutboxMessage: ...

    def verify_integrity(self) -> dict[str, str]: ...


class InMemoryWorkQueue:
    def __init__(self) -> None:
        self._lock = RLock()
        self._items: dict[str, WorkItem] = {}
        self._idempotency: dict[tuple[str, str, str], str] = {}
        self._outbox: dict[str, OutboxMessage] = {}

    @property
    def durability_mode(self) -> str:
        return "memory"

    def create(self, tenant_id: str, request: WorkItemCreate) -> WorkItem:
        with self._lock:
            project_id = assert_project_access(request.project_id)
            existing_id = self._idempotency.get((tenant_id, project_id, request.idempotency_key))
            if existing_id:
                return self._copy(self._items[existing_id])
            now = utc_now()
            available_at = _ensure_aware(request.available_at or now)
            item = WorkItem(
                id=new_id("work"),
                tenant_id=tenant_id,
                project_id=project_id,
                work_type=request.work_type,
                aggregate_id=request.aggregate_id,
                payload=request.payload,
                idempotency_key=request.idempotency_key,
                max_attempts=request.max_attempts,
                available_at=available_at,
                created_at=now,
                updated_at=now,
            )
            self._items[item.id] = item
            self._idempotency[(tenant_id, project_id, item.idempotency_key)] = item.id
            self._emit(item, "work.created", {"work_type": item.work_type})
            return self._copy(item)

    def get(self, tenant_id: str, item_id: str) -> WorkItem:
        with self._lock:
            item = self._get(tenant_id, item_id)
            return self._copy(item)

    def find_by_idempotency_key(
        self, tenant_id: str, idempotency_key: str
    ) -> WorkItem | None:
        with self._lock:
            project_id = active_project_id()
            if project_id is None:
                raise PolicyViolationError("work item lookup requires a project context")
            item_id = self._idempotency.get((tenant_id, project_id, idempotency_key))
            if item_id is None:
                return None
            return self._copy(self._items[item_id])

    def claim(self, tenant_id: str, request: WorkClaim) -> WorkItem | None:
        with self._lock:
            now = utc_now()
            candidates = sorted(
                (
                    item
                    for item in self._items.values()
                    if item.tenant_id == tenant_id
                    and (active_project_id() is None or item.project_id == active_project_id())
                    and item.work_type in request.supported_types
                    and (
                        (
                            item.status in {WorkItemStatus.QUEUED, WorkItemStatus.RETRY_WAIT}
                            and item.available_at <= now
                        )
                        or (
                            item.status == WorkItemStatus.LEASED
                            and item.lease_expires_at is not None
                            and item.lease_expires_at <= now
                        )
                    )
                ),
                key=lambda item: (item.available_at, item.created_at, item.id),
            )
            for current in candidates:
                if current.attempt >= current.max_attempts:
                    dead = self._update(
                        current,
                        status=WorkItemStatus.DEAD_LETTER,
                        lease_owner=None,
                        lease_token=None,
                        lease_expires_at=None,
                        last_error=current.last_error or "maximum attempts exhausted",
                    )
                    self._emit(dead, "work.dead_lettered", {"attempt": dead.attempt})
                    continue
                claimed = self._update(
                    current,
                    status=WorkItemStatus.LEASED,
                    attempt=current.attempt + 1,
                    lease_owner=request.worker_id,
                    lease_token=_lease_token("lease"),
                    lease_expires_at=now + timedelta(seconds=request.lease_seconds),
                    last_error=None,
                )
                self._emit(
                    claimed,
                    "work.leased",
                    {"worker_id": request.worker_id, "attempt": claimed.attempt},
                )
                return self._copy(claimed)
            return None

    def heartbeat(self, tenant_id: str, item_id: str, request: WorkHeartbeat) -> WorkItem:
        with self._lock:
            item = self._get_and_validate_lease(tenant_id, item_id, request.worker_id, request.lease_token)
            now = utc_now()
            updated = self._update(
                item,
                lease_expires_at=now + timedelta(seconds=request.extend_seconds),
            )
            self._emit(updated, "work.heartbeat", {"worker_id": request.worker_id})
            return self._copy(updated)

    def complete(self, tenant_id: str, item_id: str, request: WorkComplete) -> WorkItem:
        with self._lock:
            item = self._get_and_validate_lease(tenant_id, item_id, request.worker_id, request.lease_token)
            now = utc_now()
            updated = self._update(
                item,
                status=WorkItemStatus.COMPLETED,
                lease_owner=None,
                lease_token=None,
                lease_expires_at=None,
                result_refs=request.result_refs,
                completed_at=now,
            )
            self._emit(updated, "work.completed", {"worker_id": request.worker_id})
            return self._copy(updated)

    def fail(self, tenant_id: str, item_id: str, request: WorkFail) -> WorkItem:
        with self._lock:
            item = self._get_and_validate_lease(tenant_id, item_id, request.worker_id, request.lease_token)
            now = utc_now()
            retry = request.retryable and item.attempt < item.max_attempts
            updated = self._update(
                item,
                status=WorkItemStatus.RETRY_WAIT if retry else WorkItemStatus.DEAD_LETTER,
                available_at=now + timedelta(seconds=request.retry_delay_seconds) if retry else now,
                lease_owner=None,
                lease_token=None,
                lease_expires_at=None,
                last_error=request.error,
            )
            self._emit(
                updated,
                "work.retry_scheduled" if retry else "work.dead_lettered",
                {"worker_id": request.worker_id, "retryable": request.retryable},
            )
            return self._copy(updated)

    def claim_outbox(self, tenant_id: str, request: OutboxClaim) -> OutboxClaimResult:
        with self._lock:
            now = utc_now()
            candidates = sorted(
                (
                    message
                    for message in self._outbox.values()
                    if message.tenant_id == tenant_id
                    and (active_project_id() is None or message.project_id == active_project_id())
                    and (
                        message.status == OutboxStatus.PENDING
                        or (
                            message.status == OutboxStatus.LEASED
                            and message.lease_expires_at is not None
                            and message.lease_expires_at <= now
                        )
                    )
                ),
                key=lambda item: (item.created_at, item.id),
            )[: request.limit]
            claimed: list[OutboxMessage] = []
            for current in candidates:
                updated = current.model_copy(
                    update={
                        "status": OutboxStatus.LEASED,
                        "delivery_attempt": current.delivery_attempt + 1,
                        "lease_owner": request.publisher_id,
                        "lease_token": _lease_token("outbox"),
                        "lease_expires_at": now + timedelta(seconds=request.lease_seconds),
                    }
                )
                self._outbox[updated.id] = updated
                claimed.append(updated)
            return OutboxClaimResult(items=tuple(self._copy(item) for item in claimed), count=len(claimed))

    def ack_outbox(self, tenant_id: str, message_id: str, request: OutboxAck) -> OutboxMessage:
        with self._lock:
            message = self._outbox.get(message_id)
            if message is None or message.tenant_id != tenant_id:
                raise NotFoundError(f"outbox message not found: {message_id}")
            self._validate_outbox_lease(message, request.publisher_id, request.lease_token)
            updated = message.model_copy(
                update={
                    "status": OutboxStatus.PUBLISHED,
                    "lease_owner": None,
                    "lease_token": None,
                    "lease_expires_at": None,
                    "published_at": utc_now(),
                }
            )
            self._outbox[message_id] = updated
            return self._copy(updated)

    def verify_integrity(self) -> dict[str, str]:
        with self._lock:
            return {
                "status": "ok",
                "work_items": str(len(self._items)),
                "outbox_messages": str(len(self._outbox)),
            }

    def _emit(self, item: WorkItem, event_type: str, payload: dict[str, Any]) -> None:
        message = OutboxMessage(
            id=new_id("outbox"),
            tenant_id=item.tenant_id,
            project_id=item.project_id,
            aggregate_type="work_item",
            aggregate_id=item.id,
            event_type=event_type,
            payload=_work_event_payload(item, payload),
        )
        self._outbox[message.id] = message

    def _get(self, tenant_id: str, item_id: str) -> WorkItem:
        item = self._items.get(item_id)
        if item is None or item.tenant_id != tenant_id:
            raise NotFoundError(f"work item not found: {item_id}")
        return item

    def _get_and_validate_lease(
        self, tenant_id: str, item_id: str, worker_id: str, lease_token: str
    ) -> WorkItem:
        item = self._get(tenant_id, item_id)
        if item.status != WorkItemStatus.LEASED:
            raise PolicyViolationError(f"work item is not leased: {item.status}")
        if item.lease_owner != worker_id or item.lease_token != lease_token:
            raise PolicyViolationError("worker does not hold the active work lease")
        if item.lease_expires_at is None or item.lease_expires_at <= utc_now():
            raise PolicyViolationError("work lease has expired")
        return item

    @staticmethod
    def _validate_outbox_lease(message: OutboxMessage, owner: str, token: str) -> None:
        if message.status != OutboxStatus.LEASED or message.lease_owner != owner or message.lease_token != token:
            raise PolicyViolationError("publisher does not hold the active outbox lease")
        if message.lease_expires_at is None or message.lease_expires_at <= utc_now():
            raise PolicyViolationError("outbox lease has expired")

    def _update(self, item: WorkItem, **changes: Any) -> WorkItem:
        updated = item.model_copy(update={**changes, "version": item.version + 1, "updated_at": utc_now()})
        self._items[item.id] = updated
        return updated

    @staticmethod
    def _copy[T](value: T) -> T:
        project_id = getattr(value, "project_id", None)
        if isinstance(project_id, str):
            assert_project_access(project_id)
        if hasattr(value, "model_copy"):
            return value.model_copy(deep=True)
        return value


class SQLiteWorkQueue(InMemoryWorkQueue):
    """SQLite-backed lease queue with transactional Outbox writes."""

    _SCHEMA_VERSION = 5

    def __init__(self, path: Path) -> None:
        self._path = path.resolve()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        integrity = self.verify_integrity()
        if integrity["status"] != "ok":
            raise PersistenceError(
                f"work queue failed startup integrity verification: {integrity['status']}"
            )

    @property
    def durability_mode(self) -> str:
        return "sqlite-wal"

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    def _initialize(self) -> None:
        try:
            with self._connect() as connection:
                current_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                if current_version not in {0, 1, 2, 3, 4, self._SCHEMA_VERSION}:
                    raise PersistenceError(
                        f"unsupported state database schema: {current_version}"
                    )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS work_items (
                        id TEXT PRIMARY KEY,
                        tenant_id TEXT NOT NULL,
                        project_id TEXT NOT NULL,
                        work_type TEXT NOT NULL,
                        status TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL,
                        available_at TEXT NOT NULL,
                        lease_expires_at TEXT,
                        created_at TEXT NOT NULL,
                        model_json TEXT NOT NULL,
                        payload_sha256 TEXT NOT NULL,
                        UNIQUE(tenant_id, project_id, idempotency_key)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS outbox_messages (
                        id TEXT PRIMARY KEY,
                        tenant_id TEXT NOT NULL,
                        project_id TEXT NOT NULL,
                        aggregate_id TEXT NOT NULL,
                        status TEXT NOT NULL,
                        lease_expires_at TEXT,
                        created_at TEXT NOT NULL,
                        model_json TEXT NOT NULL,
                        payload_sha256 TEXT NOT NULL
                    )
                    """
                )
                self._ensure_hash_column(connection, "work_items")
                self._ensure_hash_column(connection, "outbox_messages")
                self._ensure_project_column(connection)
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_work_claim
                    ON work_items(tenant_id, project_id, status, work_type, available_at, lease_expires_at)
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_outbox_claim
                    ON outbox_messages(tenant_id, status, created_at, lease_expires_at)
                    """
                )
                connection.execute(f"PRAGMA user_version={self._SCHEMA_VERSION}")
            self._path.chmod(0o600)
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"failed to initialize work queue: {error}") from error

    @staticmethod
    def _ensure_hash_column(connection: sqlite3.Connection, table: str) -> None:
        columns = {
            str(row["name"])
            for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if "payload_sha256" not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN payload_sha256 TEXT")
        rows = connection.execute(
            f"SELECT id, model_json FROM {table} WHERE payload_sha256 IS NULL"
        ).fetchall()
        for row in rows:
            payload = str(row["model_json"])
            connection.execute(
                f"UPDATE {table} SET payload_sha256=? WHERE id=?",
                (hashlib.sha256(payload.encode("utf-8")).hexdigest(), row["id"]),
            )

    @staticmethod
    def _ensure_project_column(connection: sqlite3.Connection) -> None:
        columns = {
            str(row["name"])
            for row in connection.execute("PRAGMA table_info(work_items)").fetchall()
        }
        if "project_id" not in columns:
            connection.execute("ALTER TABLE work_items ADD COLUMN project_id TEXT")
        rows = connection.execute(
            "SELECT id, model_json FROM work_items WHERE project_id IS NULL OR project_id=''"
        ).fetchall()
        for row in rows:
            payload = json.loads(str(row["model_json"]))
            project_id = payload.get("project_id") or f"legacy-project-{payload.get('aggregate_id', row['id'])}"
            payload["project_id"] = project_id
            encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            connection.execute(
                "UPDATE work_items SET project_id=?, idempotency_key=?, model_json=?, payload_sha256=? WHERE id=?",
                (
                    project_id,
                    f"{project_id}:{payload.get('idempotency_key', row['id'])}",
                    encoded,
                    hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                    row["id"],
                ),
            )
        outbox_columns = {
            str(row["name"])
            for row in connection.execute("PRAGMA table_info(outbox_messages)").fetchall()
        }
        if "project_id" not in outbox_columns:
            connection.execute("ALTER TABLE outbox_messages ADD COLUMN project_id TEXT")
        rows = connection.execute(
            "SELECT id, model_json FROM outbox_messages WHERE project_id IS NULL OR project_id=''"
        ).fetchall()
        for row in rows:
            payload = json.loads(str(row["model_json"]))
            project_id = payload.get("project_id") or payload.get("payload", {}).get("project_id")
            project_id = project_id or f"legacy-project-{payload.get('aggregate_id', row['id'])}"
            payload["project_id"] = project_id
            encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            connection.execute(
                "UPDATE outbox_messages SET project_id=?, model_json=?, payload_sha256=? WHERE id=?",
                (
                    project_id,
                    encoded,
                    hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                    row["id"],
                ),
            )

    @contextmanager
    def _transaction(self):
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def create(self, tenant_id: str, request: WorkItemCreate) -> WorkItem:
        project_id = assert_project_access(request.project_id)
        scoped_key = f"{project_id}:{request.idempotency_key}"
        now = utc_now()
        available_at = _ensure_aware(request.available_at or now)
        item = WorkItem(
            id=new_id("work"),
            tenant_id=tenant_id,
            project_id=project_id,
            work_type=request.work_type,
            aggregate_id=request.aggregate_id,
            payload=request.payload,
            idempotency_key=request.idempotency_key,
            max_attempts=request.max_attempts,
            available_at=available_at,
            created_at=now,
            updated_at=now,
        )
        message = self._outbox_for(item, "work.created", {})
        try:
            with self._transaction() as connection:
                existing = connection.execute(
                    """
                    SELECT * FROM work_items
                    WHERE tenant_id=? AND project_id=? AND idempotency_key=?
                    """,
                    (tenant_id, project_id, scoped_key),
                ).fetchone()
                if existing:
                    return self._parse_item(existing)
                self._put_item(connection, item)
                self._put_outbox(connection, message)
                return item
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable work item creation failed: {error}") from error

    def get(self, tenant_id: str, item_id: str) -> WorkItem:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT * FROM work_items
                    WHERE id=? AND tenant_id=?
                    """,
                    (item_id, tenant_id),
                ).fetchone()
            if row is None:
                raise NotFoundError(f"work item not found: {item_id}")
            return self._parse_item(row)
        except NotFoundError:
            raise
        except (sqlite3.Error, ValueError) as error:
            raise PersistenceError(f"failed to read work item: {error}") from error

    def find_by_idempotency_key(
        self, tenant_id: str, idempotency_key: str
    ) -> WorkItem | None:
        try:
            project_id = active_project_id()
            if project_id is None:
                raise PolicyViolationError("work item lookup requires a project context")
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT * FROM work_items
                    WHERE tenant_id=? AND project_id=? AND idempotency_key=?
                    """,
                    (tenant_id, project_id, f"{project_id}:{idempotency_key}"),
                ).fetchone()
            return self._parse_item(row) if row is not None else None
        except (sqlite3.Error, ValueError) as error:
            raise PersistenceError(
                f"failed to read work item by idempotency key: {error}"
            ) from error

    def claim(self, tenant_id: str, request: WorkClaim) -> WorkItem | None:
        now = utc_now()
        project_id = active_project_id()
        if project_id is None:
            raise PolicyViolationError("work claiming requires a project context")
        placeholders = ",".join("?" for _ in request.supported_types)
        try:
            with self._transaction() as connection:
                rows = connection.execute(
                    f"""
                    SELECT * FROM work_items
                    WHERE tenant_id=? AND project_id=? AND work_type IN ({placeholders}) AND (
                        (status IN ('queued','retry_wait') AND available_at<=?)
                        OR (
                            status='leased'
                            AND lease_expires_at IS NOT NULL
                            AND lease_expires_at<=?
                        )
                    )
                    ORDER BY available_at, created_at, id
                    LIMIT 100
                    """,
                    (
                        tenant_id,
                        project_id,
                        *[item.value for item in request.supported_types],
                        now.isoformat(),
                        now.isoformat(),
                    ),
                ).fetchall()
                for row in rows:
                    current = self._parse_item(row)
                    if current.attempt >= current.max_attempts:
                        dead = current.model_copy(
                            update={
                                "status": WorkItemStatus.DEAD_LETTER,
                                "lease_owner": None,
                                "lease_token": None,
                                "lease_expires_at": None,
                                "last_error": current.last_error
                                or "maximum attempts exhausted",
                                "version": current.version + 1,
                                "updated_at": now,
                            }
                        )
                        self._put_item(connection, dead)
                        self._put_outbox(
                            connection,
                            self._outbox_for(
                                dead,
                                "work.dead_lettered",
                                {"attempt": dead.attempt},
                            ),
                        )
                        continue
                    claimed = current.model_copy(
                        update={
                            "status": WorkItemStatus.LEASED,
                            "attempt": current.attempt + 1,
                            "lease_owner": request.worker_id,
                            "lease_token": _lease_token("lease"),
                            "lease_expires_at": now
                            + timedelta(seconds=request.lease_seconds),
                            "last_error": None,
                            "version": current.version + 1,
                            "updated_at": now,
                        }
                    )
                    self._put_item(connection, claimed)
                    self._put_outbox(
                        connection,
                        self._outbox_for(
                            claimed,
                            "work.leased",
                            {
                                "worker_id": request.worker_id,
                                "attempt": claimed.attempt,
                            },
                        ),
                    )
                    return claimed
                return None
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable work claim failed: {error}") from error

    def heartbeat(self, tenant_id: str, item_id: str, request: WorkHeartbeat) -> WorkItem:
        try:
            with self._transaction() as connection:
                current = self._load_leased_for_update(
                    connection,
                    tenant_id,
                    item_id,
                    request.worker_id,
                    request.lease_token,
                )
                now = utc_now()
                updated = current.model_copy(
                    update={
                        "lease_expires_at": now
                        + timedelta(seconds=request.extend_seconds),
                        "version": current.version + 1,
                        "updated_at": now,
                    }
                )
                self._put_item(connection, updated)
                self._put_outbox(
                    connection,
                    self._outbox_for(
                        updated,
                        "work.heartbeat",
                        {"worker_id": request.worker_id},
                    ),
                )
                return updated
        except (NotFoundError, PolicyViolationError, PersistenceError):
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable work heartbeat failed: {error}") from error

    def complete(self, tenant_id: str, item_id: str, request: WorkComplete) -> WorkItem:
        try:
            with self._transaction() as connection:
                current = self._load_leased_for_update(
                    connection,
                    tenant_id,
                    item_id,
                    request.worker_id,
                    request.lease_token,
                )
                now = utc_now()
                updated = current.model_copy(
                    update={
                        "status": WorkItemStatus.COMPLETED,
                        "lease_owner": None,
                        "lease_token": None,
                        "lease_expires_at": None,
                        "result_refs": request.result_refs,
                        "completed_at": now,
                        "version": current.version + 1,
                        "updated_at": now,
                    }
                )
                self._put_item(connection, updated)
                self._put_outbox(
                    connection,
                    self._outbox_for(
                        updated,
                        "work.completed",
                        {"worker_id": request.worker_id},
                    ),
                )
                return updated
        except (NotFoundError, PolicyViolationError, PersistenceError):
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable work completion failed: {error}") from error

    def fail(self, tenant_id: str, item_id: str, request: WorkFail) -> WorkItem:
        try:
            with self._transaction() as connection:
                current = self._load_leased_for_update(
                    connection,
                    tenant_id,
                    item_id,
                    request.worker_id,
                    request.lease_token,
                )
                now = utc_now()
                retry = request.retryable and current.attempt < current.max_attempts
                updated = current.model_copy(
                    update={
                        "status": WorkItemStatus.RETRY_WAIT
                        if retry
                        else WorkItemStatus.DEAD_LETTER,
                        "available_at": now
                        + timedelta(seconds=request.retry_delay_seconds)
                        if retry
                        else now,
                        "lease_owner": None,
                        "lease_token": None,
                        "lease_expires_at": None,
                        "last_error": request.error,
                        "version": current.version + 1,
                        "updated_at": now,
                    }
                )
                self._put_item(connection, updated)
                self._put_outbox(
                    connection,
                    self._outbox_for(
                        updated,
                        "work.retry_scheduled" if retry else "work.dead_lettered",
                        {
                            "worker_id": request.worker_id,
                            "retryable": request.retryable,
                        },
                    ),
                )
                return updated
        except (NotFoundError, PolicyViolationError, PersistenceError):
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable work failure write failed: {error}") from error

    def claim_outbox(self, tenant_id: str, request: OutboxClaim) -> OutboxClaimResult:
        now = utc_now()
        project_id = active_project_id()
        if project_id is None:
            raise PolicyViolationError("outbox claiming requires a project context")
        try:
            with self._transaction() as connection:
                rows = connection.execute(
                    """
                    SELECT * FROM outbox_messages
                    WHERE tenant_id=? AND project_id=? AND (
                        status='pending'
                        OR (
                            status='leased'
                            AND lease_expires_at IS NOT NULL
                            AND lease_expires_at<=?
                        )
                    )
                    ORDER BY created_at, id
                    LIMIT ?
                    """,
                    (tenant_id, project_id, now.isoformat(), request.limit),
                ).fetchall()
                claimed: list[OutboxMessage] = []
                for row in rows:
                    current = self._parse_outbox(row)
                    updated = current.model_copy(
                        update={
                            "status": OutboxStatus.LEASED,
                            "delivery_attempt": current.delivery_attempt + 1,
                            "lease_owner": request.publisher_id,
                            "lease_token": _lease_token("outbox"),
                            "lease_expires_at": now
                            + timedelta(seconds=request.lease_seconds),
                        }
                    )
                    self._put_outbox(connection, updated)
                    claimed.append(updated)
                return OutboxClaimResult(items=tuple(claimed), count=len(claimed))
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable outbox claim failed: {error}") from error

    def ack_outbox(self, tenant_id: str, message_id: str, request: OutboxAck) -> OutboxMessage:
        try:
            with self._transaction() as connection:
                row = connection.execute(
                    """
                    SELECT * FROM outbox_messages
                    WHERE id=? AND tenant_id=?
                    """,
                    (message_id, tenant_id),
                ).fetchone()
                if row is None:
                    raise NotFoundError(f"outbox message not found: {message_id}")
                current = self._parse_outbox(row)
                self._validate_outbox(
                    current,
                    request.publisher_id,
                    request.lease_token,
                )
                updated = current.model_copy(
                    update={
                        "status": OutboxStatus.PUBLISHED,
                        "lease_owner": None,
                        "lease_token": None,
                        "lease_expires_at": None,
                        "published_at": utc_now(),
                    }
                )
                self._put_outbox(connection, updated)
                return updated
        except (NotFoundError, PolicyViolationError, PersistenceError):
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"durable outbox acknowledgement failed: {error}") from error

    def verify_integrity(self) -> dict[str, str]:
        try:
            counts: dict[str, int] = {}
            with self._connect() as connection:
                database_check = str(
                    connection.execute("PRAGMA integrity_check").fetchone()[0]
                )
                if database_check != "ok":
                    return {"status": "corrupt", "records": "0"}
                for table, parser in (
                    ("work_items", self._parse_item),
                    ("outbox_messages", self._parse_outbox),
                ):
                    rows = connection.execute(
                        f"SELECT * FROM {table}"
                    ).fetchall()
                    counts[table] = len(rows)
                    for row in rows:
                        parser(row)
            return {
                "status": "ok",
                "work_items": str(counts["work_items"]),
                "outbox_messages": str(counts["outbox_messages"]),
            }
        except (sqlite3.Error, PersistenceError, ValueError):
            return {"status": "corrupt", "records": "0"}

    def _load_leased_for_update(
        self,
        connection: sqlite3.Connection,
        tenant_id: str,
        item_id: str,
        worker_id: str,
        token: str,
    ) -> WorkItem:
        row = connection.execute(
            """
            SELECT * FROM work_items
            WHERE id=? AND tenant_id=?
            """,
            (item_id, tenant_id),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"work item not found: {item_id}")
        current = self._parse_item(row)
        self._validate_lease(current, worker_id, token)
        return current

    @staticmethod
    def _validate_lease(item: WorkItem, worker_id: str, token: str) -> None:
        if item.status != WorkItemStatus.LEASED or item.lease_owner != worker_id or item.lease_token != token:
            raise PolicyViolationError("worker does not hold the active work lease")
        if item.lease_expires_at is None or item.lease_expires_at <= utc_now():
            raise PolicyViolationError("work lease has expired")

    @staticmethod
    def _validate_outbox(message: OutboxMessage, owner: str, token: str) -> None:
        if message.status != OutboxStatus.LEASED or message.lease_owner != owner or message.lease_token != token:
            raise PolicyViolationError("publisher does not hold the active outbox lease")
        if message.lease_expires_at is None or message.lease_expires_at <= utc_now():
            raise PolicyViolationError("outbox lease has expired")

    @staticmethod
    def _outbox_for(item: WorkItem, event_type: str, payload: dict[str, Any]) -> OutboxMessage:
        return OutboxMessage(
            id=new_id("outbox"),
            tenant_id=item.tenant_id,
            project_id=item.project_id,
            aggregate_type="work_item",
            aggregate_id=item.id,
            event_type=event_type,
            payload=_work_event_payload(item, payload),
        )

    @staticmethod
    def _put_item(connection: sqlite3.Connection, item: WorkItem) -> None:
        payload = item.model_dump_json()
        payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        connection.execute(
            """
            INSERT INTO work_items(
                id, tenant_id, project_id, work_type, status, idempotency_key,
                available_at, lease_expires_at, created_at, model_json, payload_sha256
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status=excluded.status,
                available_at=excluded.available_at,
                lease_expires_at=excluded.lease_expires_at,
                model_json=excluded.model_json,
                payload_sha256=excluded.payload_sha256
            """,
            (
                item.id,
                item.tenant_id,
                item.project_id,
                item.work_type.value,
                item.status.value,
                f"{item.project_id}:{item.idempotency_key}",
                item.available_at.isoformat(),
                item.lease_expires_at.isoformat() if item.lease_expires_at else None,
                item.created_at.isoformat(),
                payload,
                payload_hash,
            ),
        )

    @staticmethod
    def _put_outbox(connection: sqlite3.Connection, message: OutboxMessage) -> None:
        payload = message.model_dump_json()
        payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        connection.execute(
            """
            INSERT INTO outbox_messages(
                id, tenant_id, project_id, aggregate_id, status, lease_expires_at,
                created_at, model_json, payload_sha256
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status=excluded.status,
                lease_expires_at=excluded.lease_expires_at,
                model_json=excluded.model_json,
                payload_sha256=excluded.payload_sha256
            """,
            (
                message.id,
                message.tenant_id,
                message.project_id,
                message.aggregate_id,
                message.status.value,
                message.lease_expires_at.isoformat()
                if message.lease_expires_at
                else None,
                message.created_at.isoformat(),
                payload,
                payload_hash,
            ),
        )

    @staticmethod
    def _parse_item(row: sqlite3.Row) -> WorkItem:
        payload = str(row["model_json"])
        try:
            SQLiteWorkQueue._validate_payload_hash(payload, str(row["payload_sha256"]))
            item = WorkItem.model_validate_json(payload)
            SQLiteWorkQueue._validate_item_columns(row, item)
            assert_project_access(item.project_id)
            return item
        except (ValueError, PersistenceError) as error:
            raise PersistenceError(f"corrupt work item payload: {error}") from error

    @staticmethod
    def _parse_outbox(row: sqlite3.Row) -> OutboxMessage:
        payload = str(row["model_json"])
        try:
            SQLiteWorkQueue._validate_payload_hash(payload, str(row["payload_sha256"]))
            message = OutboxMessage.model_validate_json(payload)
            SQLiteWorkQueue._validate_outbox_columns(row, message)
            assert_project_access(message.project_id)
            return message
        except (ValueError, PersistenceError) as error:
            raise PersistenceError(f"corrupt outbox payload: {error}") from error

    @staticmethod
    def _validate_payload_hash(payload: str, stored_hash: str) -> None:
        actual_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        if actual_hash != stored_hash:
            raise PersistenceError("stored payload hash mismatch")

    @staticmethod
    def _validate_item_columns(row: sqlite3.Row, item: WorkItem) -> None:
        expected = {
            "id": item.id,
            "tenant_id": item.tenant_id,
            "project_id": item.project_id,
            "work_type": item.work_type.value,
            "status": item.status.value,
            "idempotency_key": f"{item.project_id}:{item.idempotency_key}",
            "available_at": item.available_at.isoformat(),
            "lease_expires_at": item.lease_expires_at.isoformat()
            if item.lease_expires_at
            else None,
            "created_at": item.created_at.isoformat(),
        }
        for column, value in expected.items():
            if row[column] != value:
                raise PersistenceError(f"work item column mismatch: {column}")

    @staticmethod
    def _validate_outbox_columns(row: sqlite3.Row, message: OutboxMessage) -> None:
        expected = {
            "id": message.id,
            "tenant_id": message.tenant_id,
            "project_id": message.project_id,
            "aggregate_id": message.aggregate_id,
            "status": message.status.value,
            "lease_expires_at": message.lease_expires_at.isoformat()
            if message.lease_expires_at
            else None,
            "created_at": message.created_at.isoformat(),
        }
        for column, value in expected.items():
            if row[column] != value:
                raise PersistenceError(f"outbox column mismatch: {column}")
