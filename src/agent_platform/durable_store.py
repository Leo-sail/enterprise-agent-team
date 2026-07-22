from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from .domain import (
    AgentInstance,
    ArtifactBundle,
    FinalAcceptanceDossier,
    FinalAcceptanceEvent,
    FinalDistributionBundle,
    GraphCheckpoint,
    GraphEvent,
    GraphNodeExecution,
    GraphRun,
    HarnessCheckpoint,
    HarnessRun,
    HarnessRunEvent,
    IdentityAuditEvent,
    IdentitySession,
    LifecycleEvent,
    LifecycleGateSignature,
    LifecycleRun,
    MemoryRecord,
    MemoryEvent,
    MemoryReflectionRun,
    ModelInvocation,
    ModelInvocationEvent,
    ModelRoutingEvent,
    ModelRoutingPolicy,
    OptimizationCandidate,
    OptimizationCandidateEvent,
    OptimizationDeployment,
    OptimizationDeploymentEvent,
    OptimizationEvaluation,
    OptimizationFailureObservation,
    ReleaseEvent,
    ReleaseRun,
    ReleaseTargetState,
    SandboxRun,
    SandboxRunEvent,
    Task,
    TaskEvent,
    ToolExecutionRecord,
    ToolExecutionLedgerEntry,
    ToolReconciliationEvent,
)
from .errors import PersistenceError
from .store import InMemoryStore


ModelT = TypeVar("ModelT", bound=BaseModel)
SCHEMA_VERSION = 5


class SQLiteJournal:
    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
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
                if current_version not in {0, 1, 2, 3, 4, SCHEMA_VERSION}:
                    raise PersistenceError(
                        f"unsupported state database schema: {current_version}"
                    )
                if current_version == 4:
                    self._backup_before_project_migration(connection)
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS snapshots (
                        kind TEXT NOT NULL,
                        entity_id TEXT NOT NULL,
                        tenant_id TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        payload_sha256 TEXT NOT NULL,
                        immutable INTEGER NOT NULL DEFAULT 0,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (kind, entity_id)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS events (
                        kind TEXT NOT NULL,
                        stream_id TEXT NOT NULL,
                        sequence INTEGER NOT NULL,
                        event_id TEXT NOT NULL UNIQUE,
                        tenant_id TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        payload_sha256 TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        PRIMARY KEY (kind, stream_id, sequence)
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_snapshots_tenant ON snapshots(tenant_id, kind)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_events_tenant ON events(tenant_id, kind, stream_id)"
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS work_items (
                        id TEXT PRIMARY KEY,
                        tenant_id TEXT NOT NULL,
                        work_type TEXT NOT NULL,
                        status TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL,
                        available_at TEXT NOT NULL,
                        lease_expires_at TEXT,
                        created_at TEXT NOT NULL,
                        model_json TEXT NOT NULL,
                        payload_sha256 TEXT NOT NULL,
                        UNIQUE(tenant_id, idempotency_key)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_work_claim
                    ON work_items(tenant_id, status, work_type, available_at, lease_expires_at)
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS outbox_messages (
                        id TEXT PRIMARY KEY,
                        tenant_id TEXT NOT NULL,
                        aggregate_id TEXT NOT NULL,
                        status TEXT NOT NULL,
                        lease_expires_at TEXT,
                        created_at TEXT NOT NULL,
                        model_json TEXT NOT NULL,
                        payload_sha256 TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_outbox_claim
                    ON outbox_messages(tenant_id, status, created_at, lease_expires_at)
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS execution_keys (
                        tenant_id TEXT NOT NULL,
                        execution_key TEXT NOT NULL,
                        run_kind TEXT NOT NULL,
                        run_id TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        PRIMARY KEY (tenant_id, execution_key)
                    )
                    """
                )
                self._migrate_execution_key_schema(connection)
                if current_version < 5:
                    self._migrate_project_boundaries(connection)
                connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            self.path.chmod(0o600)
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"failed to initialize state database: {error}") from error

    @staticmethod
    def _migrate_execution_key_schema(connection: sqlite3.Connection) -> None:
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='execution_keys'"
        ).fetchone()
        normalized = " ".join(str(row["sql"]).split()) if row is not None else ""
        if "UNIQUE (run_kind, run_id)" not in normalized:
            return
        connection.execute("ALTER TABLE execution_keys RENAME TO execution_keys_v3")
        connection.execute(
            """
            CREATE TABLE execution_keys (
                tenant_id TEXT NOT NULL,
                execution_key TEXT NOT NULL,
                run_kind TEXT NOT NULL,
                run_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, execution_key)
            )
            """
        )
        connection.execute(
            """
            INSERT INTO execution_keys(
                tenant_id, execution_key, run_kind, run_id, created_at
            )
            SELECT tenant_id, execution_key, run_kind, run_id, created_at
            FROM execution_keys_v3
            """
        )
        connection.execute("DROP TABLE execution_keys_v3")

    def _backup_before_project_migration(
        self,
        connection: sqlite3.Connection,
    ) -> None:
        backup_root = self.path.parent / "backups"
        backup_root.mkdir(parents=True, exist_ok=True)
        backup_root.chmod(0o700)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = backup_root / f"platform-v4-before-project-isolation-{timestamp}.sqlite3"
        with sqlite3.connect(backup_path) as destination:
            connection.backup(destination)
        backup_path.chmod(0o600)

    @staticmethod
    def _migrate_project_boundaries(connection: sqlite3.Connection) -> None:
        rows = connection.execute(
            "SELECT kind, entity_id, payload FROM snapshots"
        ).fetchall()
        snapshots: dict[tuple[str, str], dict[str, Any]] = {}
        for row in rows:
            snapshots[(str(row["kind"]), str(row["entity_id"]))] = json.loads(
                str(row["payload"])
            )

        task_projects: dict[str, str] = {}
        lifecycle_projects: dict[str, str] = {}
        graph_projects: dict[str, str] = {}
        release_projects: dict[str, str] = {}
        candidate_projects: dict[str, str] = {}
        deployment_projects: dict[str, str] = {}
        model_invocation_projects: dict[str, str] = {}
        tool_ledger_projects: dict[str, str] = {}
        for (kind, entity_id), payload in snapshots.items():
            if kind != "lifecycle_run":
                continue
            project_id = str(payload.get("project_id") or f"legacy-project-{entity_id}")
            lifecycle_projects[entity_id] = project_id
            if payload.get("task_id"):
                task_projects[str(payload["task_id"])] = project_id
            if payload.get("graph_run_id"):
                graph_projects[str(payload["graph_run_id"])] = project_id

        for (kind, entity_id), payload in snapshots.items():
            if kind == "task":
                task_projects.setdefault(entity_id, f"legacy-project-{entity_id}")
            elif kind == "graph_run":
                graph_projects.setdefault(
                    entity_id,
                    task_projects.get(str(payload.get("task_id")), f"legacy-project-{entity_id}"),
                )
            elif kind == "release_run":
                release_projects[entity_id] = graph_projects.get(
                    str(payload.get("graph_run_id")),
                    f"legacy-project-{entity_id}",
                )
            elif kind == "optimization_candidate":
                candidate_projects[entity_id] = str(
                    payload.get("project_id") or "legacy-system-optimization"
                )
            elif kind == "optimization_deployment":
                deployment_projects[entity_id] = str(
                    payload.get("project_id") or "legacy-system-optimization"
                )
        for (kind, entity_id), payload in snapshots.items():
            if kind == "model_invocation":
                model_invocation_projects[entity_id] = task_projects.get(
                    str(payload.get("task_id")),
                    f"legacy-project-{entity_id}",
                )
            elif kind == "tool_execution_ledger":
                tool_ledger_projects[entity_id] = task_projects.get(
                    str(payload.get("task_id")),
                    f"legacy-project-{entity_id}",
                )

        def project_for(kind: str, entity_id: str, payload: dict[str, Any]) -> str | None:
            if kind == "task":
                return task_projects[entity_id]
            if kind in {"graph_run", "graph_checkpoint", "graph_node_execution"}:
                return graph_projects.get(
                    str(payload.get("graph_run_id") or entity_id),
                    task_projects.get(str(payload.get("task_id"))),
                )
            if kind in {
                "harness_run",
                "harness_checkpoint",
                "tool_execution",
                "tool_execution_ledger",
                "artifact_bundle",
                "sandbox_run",
                "model_invocation",
            }:
                return task_projects.get(str(payload.get("task_id")))
            if kind == "agent_instance":
                legacy = payload.get("project_id")
                return task_projects.get(str(legacy), str(legacy) if legacy else f"legacy-project-{entity_id}")
            if kind == "lifecycle_run":
                return lifecycle_projects[entity_id]
            if kind == "lifecycle_signature":
                return lifecycle_projects.get(str(payload.get("lifecycle_run_id")))
            if kind in {"optimization_candidate", "optimization_evaluation"}:
                return candidate_projects.get(
                    str(payload.get("candidate_id") or entity_id),
                    "legacy-system-optimization",
                )
            if kind == "optimization_failure_observation":
                return str(payload.get("project_id") or "legacy-system-optimization")
            if kind == "optimization_deployment":
                return deployment_projects[entity_id]
            if kind in {"release_run", "release_target"}:
                if kind == "release_run":
                    return release_projects[entity_id]
                active = str(payload.get("active_release_id") or payload.get("previous_release_id") or "")
                return release_projects.get(active, f"legacy-project-{entity_id}")
            return None

        for (kind, entity_id), payload in snapshots.items():
            if kind in {"memory", "memory_reflection"}:
                continue
            project_id = project_for(kind, entity_id, payload)
            if project_id is None:
                continue
            payload["project_id"] = project_id
            if kind == "artifact_bundle":
                payload.setdefault("manifest_schema_version", "1.0.0")
            if kind == "harness_run":
                payload.setdefault("project_rules_sha256", "0" * 64)
            encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            connection.execute(
                "UPDATE snapshots SET payload=?, payload_sha256=? WHERE kind=? AND entity_id=?",
                (
                    encoded,
                    hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                    kind,
                    entity_id,
                ),
            )

        event_project_maps = {
            "task_event": task_projects,
            "graph_event": graph_projects,
            "harness_event": task_projects,
            "sandbox_event": task_projects,
            "model_invocation_event": model_invocation_projects,
            "lifecycle_event": lifecycle_projects,
            "optimization_candidate_event": candidate_projects,
            "optimization_deployment_event": deployment_projects,
            "release_event": release_projects,
            "tool_reconciliation_event": tool_ledger_projects,
        }
        event_rows = connection.execute(
            "SELECT kind, stream_id, event_id, payload FROM events"
        ).fetchall()
        for row in event_rows:
            kind = str(row["kind"])
            mapping = event_project_maps.get(kind)
            if mapping is None:
                continue
            payload = json.loads(str(row["payload"]))
            stream_id = str(row["stream_id"])
            project_id = mapping.get(stream_id)
            if project_id is None and payload.get("task_id"):
                project_id = task_projects.get(str(payload["task_id"]))
            if project_id is None:
                project_id = f"legacy-project-{stream_id}"
            payload["project_id"] = project_id
            encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            connection.execute(
                "UPDATE events SET payload=?, payload_sha256=? WHERE event_id=?",
                (
                    encoded,
                    hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                    row["event_id"],
                ),
            )

        connection.execute("DELETE FROM events WHERE kind='memory_event'")
        connection.execute("DELETE FROM snapshots WHERE kind IN ('memory','memory_reflection')")

    @staticmethod
    def _serialize(model: BaseModel) -> tuple[str, str]:
        payload = model.model_dump_json()
        return payload, hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def write_snapshot(
        self,
        kind: str,
        entity_id: str,
        tenant_id: str,
        model: BaseModel,
        *,
        immutable: bool = False,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._put_snapshot(
                    connection,
                    kind,
                    entity_id,
                    tenant_id,
                    model,
                    immutable=immutable,
                )
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"state snapshot write failed: {error}") from error

    def write_snapshot_and_event(
        self,
        snapshot_kind: str,
        snapshot_id: str,
        tenant_id: str,
        snapshot: BaseModel,
        event_kind: str,
        stream_id: str,
        event: BaseModel,
        *,
        expected_version: int | None = None,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                if expected_version is not None:
                    self._ensure_snapshot_version(
                        connection,
                        snapshot_kind,
                        snapshot_id,
                        expected_version,
                    )
                self._put_snapshot(
                    connection,
                    snapshot_kind,
                    snapshot_id,
                    tenant_id,
                    snapshot,
                    immutable=False,
                )
                self._insert_event(connection, event_kind, stream_id, tenant_id, event)
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"atomic state and event write failed: {error}") from error

    def write_snapshots_and_event(
        self,
        primary_kind: str,
        primary_id: str,
        tenant_id: str,
        primary: BaseModel,
        related_kind: str,
        related_id: str,
        related: BaseModel,
        event_kind: str,
        stream_id: str,
        event: BaseModel,
        *,
        expected_version: int,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._ensure_snapshot_version(
                    connection,
                    primary_kind,
                    primary_id,
                    expected_version,
                )
                self._put_snapshot(
                    connection,
                    primary_kind,
                    primary_id,
                    tenant_id,
                    primary,
                    immutable=False,
                )
                self._put_snapshot(
                    connection,
                    related_kind,
                    related_id,
                    tenant_id,
                    related,
                    immutable=True,
                )
                self._insert_event(
                    connection,
                    event_kind,
                    stream_id,
                    tenant_id,
                    event,
                )
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(
                f"atomic related state and event write failed: {error}"
            ) from error

    def write_mutable_snapshots_and_event(
        self,
        primary_kind: str,
        primary_id: str,
        tenant_id: str,
        primary: BaseModel,
        related_kind: str,
        related_id: str,
        related: BaseModel,
        event_kind: str,
        stream_id: str,
        event: BaseModel,
        *,
        expected_primary_version: int,
        expected_related_version: int | None,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._ensure_snapshot_version(
                    connection,
                    primary_kind,
                    primary_id,
                    expected_primary_version,
                )
                related_row = connection.execute(
                    "SELECT payload FROM snapshots WHERE kind=? AND entity_id=?",
                    (related_kind, related_id),
                ).fetchone()
                if expected_related_version is None:
                    if related_row is not None:
                        raise PersistenceError(
                            f"related snapshot already exists: {related_kind}/{related_id}"
                        )
                else:
                    self._ensure_snapshot_version(
                        connection,
                        related_kind,
                        related_id,
                        expected_related_version,
                    )
                self._put_snapshot(
                    connection,
                    primary_kind,
                    primary_id,
                    tenant_id,
                    primary,
                    immutable=False,
                )
                self._put_snapshot(
                    connection,
                    related_kind,
                    related_id,
                    tenant_id,
                    related,
                    immutable=False,
                )
                self._insert_event(
                    connection,
                    event_kind,
                    stream_id,
                    tenant_id,
                    event,
                )
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(
                f"atomic mutable related state and event write failed: {error}"
            ) from error

    @staticmethod
    def _ensure_snapshot_version(
        connection: sqlite3.Connection,
        kind: str,
        entity_id: str,
        expected_version: int,
    ) -> None:
        row = connection.execute(
            "SELECT payload FROM snapshots WHERE kind=? AND entity_id=?",
            (kind, entity_id),
        ).fetchone()
        if row is None:
            raise PersistenceError(f"snapshot not found for version check: {kind}/{entity_id}")
        try:
            actual_version = int(json.loads(str(row["payload"]))["version"])
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise PersistenceError(
                f"snapshot version is invalid: {kind}/{entity_id}"
            ) from error
        if actual_version != expected_version:
            raise PersistenceError(
                "snapshot version changed: "
                f"{kind}/{entity_id}; expected {expected_version}, actual {actual_version}"
            )

    def write_snapshot_with_execution_claim(
        self,
        kind: str,
        entity_id: str,
        tenant_id: str,
        execution_key: str,
        model: BaseModel,
    ) -> None:
        self.write_snapshot_with_execution_claims(
            kind,
            entity_id,
            tenant_id,
            (execution_key,),
            model,
        )

    def write_snapshot_with_execution_claim_and_event(
        self,
        snapshot_kind: str,
        snapshot_id: str,
        tenant_id: str,
        execution_key: str,
        snapshot: BaseModel,
        event_kind: str,
        stream_id: str,
        event: BaseModel,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._claim_execution_key(
                    connection,
                    tenant_id,
                    execution_key,
                    snapshot_kind,
                    snapshot_id,
                )
                self._put_snapshot(
                    connection,
                    snapshot_kind,
                    snapshot_id,
                    tenant_id,
                    snapshot,
                    immutable=False,
                )
                self._insert_event(
                    connection,
                    event_kind,
                    stream_id,
                    tenant_id,
                    event,
                )
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.IntegrityError as error:
            raise PersistenceError(
                f"execution key claim conflict: {tenant_id}"
            ) from error
        except sqlite3.Error as error:
            raise PersistenceError(
                f"atomic execution claim and event write failed: {error}"
            ) from error

    def write_snapshot_with_execution_claims(
        self,
        kind: str,
        entity_id: str,
        tenant_id: str,
        execution_keys: tuple[str, ...],
        model: BaseModel,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                for execution_key in execution_keys:
                    self._claim_execution_key(
                        connection,
                        tenant_id,
                        execution_key,
                        kind,
                        entity_id,
                    )
                self._put_snapshot(
                    connection,
                    kind,
                    entity_id,
                    tenant_id,
                    model,
                    immutable=False,
                )
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.IntegrityError as error:
            raise PersistenceError(
                f"execution key claim conflict: {tenant_id}"
            ) from error
        except sqlite3.Error as error:
            raise PersistenceError(f"execution claim write failed: {error}") from error

    def append_event(
        self,
        kind: str,
        stream_id: str,
        tenant_id: str,
        event: BaseModel,
    ) -> None:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._insert_event(connection, kind, stream_id, tenant_id, event)
                connection.commit()
        except PersistenceError:
            raise
        except sqlite3.Error as error:
            raise PersistenceError(f"immutable event append failed: {error}") from error

    def _put_snapshot(
        self,
        connection: sqlite3.Connection,
        kind: str,
        entity_id: str,
        tenant_id: str,
        model: BaseModel,
        *,
        immutable: bool,
    ) -> None:
        payload, payload_hash = self._serialize(model)
        existing = connection.execute(
            "SELECT payload_sha256, immutable FROM snapshots WHERE kind=? AND entity_id=?",
            (kind, entity_id),
        ).fetchone()
        if existing and (bool(existing["immutable"]) or immutable):
            if existing["payload_sha256"] != payload_hash:
                raise PersistenceError(f"immutable snapshot conflict: {kind}/{entity_id}")
            return
        connection.execute(
            """
            INSERT INTO snapshots(kind, entity_id, tenant_id, payload, payload_sha256, immutable, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(kind, entity_id) DO UPDATE SET
                tenant_id=excluded.tenant_id,
                payload=excluded.payload,
                payload_sha256=excluded.payload_sha256,
                updated_at=excluded.updated_at
            """,
            (kind, entity_id, tenant_id, payload, payload_hash, int(immutable), self._now()),
        )

    @staticmethod
    def _claim_execution_key(
        connection: sqlite3.Connection,
        tenant_id: str,
        execution_key: str,
        run_kind: str,
        run_id: str,
    ) -> None:
        existing = connection.execute(
            """
            SELECT run_kind, run_id FROM execution_keys
            WHERE tenant_id=? AND execution_key=?
            """,
            (tenant_id, execution_key),
        ).fetchone()
        if existing is not None:
            if existing["run_kind"] != run_kind or existing["run_id"] != run_id:
                raise PersistenceError(
                    f"execution key already claimed: {tenant_id}/{execution_key}"
                )
            return
        connection.execute(
            """
            INSERT INTO execution_keys(
                tenant_id, execution_key, run_kind, run_id, created_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (tenant_id, execution_key, run_kind, run_id, SQLiteJournal._now()),
        )

    def _insert_event(
        self,
        connection: sqlite3.Connection,
        kind: str,
        stream_id: str,
        tenant_id: str,
        event: BaseModel,
    ) -> None:
        payload, payload_hash = self._serialize(event)
        sequence = int(getattr(event, "sequence"))
        event_id = str(getattr(event, "id"))
        existing = connection.execute(
            """
            SELECT event_id, payload_sha256 FROM events
            WHERE kind=? AND stream_id=? AND sequence=?
            """,
            (kind, stream_id, sequence),
        ).fetchone()
        if existing:
            if existing["event_id"] != event_id or existing["payload_sha256"] != payload_hash:
                raise PersistenceError(
                    f"immutable event sequence conflict: {kind}/{stream_id}/{sequence}"
                )
            return
        last_sequence = int(
            connection.execute(
                "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE kind=? AND stream_id=?",
                (kind, stream_id),
            ).fetchone()[0]
        )
        if sequence != last_sequence + 1:
            raise PersistenceError(
                f"event sequence gap for {kind}/{stream_id}: expected {last_sequence + 1}, got {sequence}"
            )
        connection.execute(
            """
            INSERT INTO events(kind, stream_id, sequence, event_id, tenant_id,
                               payload, payload_sha256, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (kind, stream_id, sequence, event_id, tenant_id, payload, payload_hash, self._now()),
        )

    def load_snapshots(self, kind: str, model_type: type[ModelT]) -> tuple[ModelT, ...]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT payload, payload_sha256 FROM snapshots WHERE kind=? ORDER BY updated_at, entity_id",
                    (kind,),
                ).fetchall()
            return tuple(self._parse_row(kind, row, model_type) for row in rows)
        except PersistenceError:
            raise
        except (sqlite3.Error, ValueError) as error:
            raise PersistenceError(f"failed to restore snapshots for {kind}: {error}") from error

    def load_events(self, kind: str, model_type: type[ModelT]) -> tuple[ModelT, ...]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT payload, payload_sha256 FROM events
                    WHERE kind=? ORDER BY stream_id, sequence
                    """,
                    (kind,),
                ).fetchall()
            return tuple(self._parse_row(kind, row, model_type) for row in rows)
        except PersistenceError:
            raise
        except (sqlite3.Error, ValueError) as error:
            raise PersistenceError(f"failed to restore events for {kind}: {error}") from error

    @staticmethod
    def _parse_row(kind: str, row: sqlite3.Row, model_type: type[ModelT]) -> ModelT:
        payload = str(row["payload"])
        actual_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        if actual_hash != row["payload_sha256"]:
            raise PersistenceError(f"stored payload hash mismatch: {kind}")
        return model_type.model_validate_json(payload)

    def verify_integrity(self) -> dict[str, str]:
        try:
            records = 0
            with self._connect() as connection:
                for table in ("snapshots", "events"):
                    rows = connection.execute(
                        f"SELECT payload, payload_sha256 FROM {table}"
                    ).fetchall()
                    records += len(rows)
                    for row in rows:
                        payload = str(row["payload"])
                        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != row["payload_sha256"]:
                            return {"status": "corrupt", "records": str(records)}
                streams = connection.execute(
                    """
                    SELECT kind, stream_id, MIN(sequence), MAX(sequence), COUNT(*)
                    FROM events GROUP BY kind, stream_id
                    """
                ).fetchall()
                for row in streams:
                    if row[2] != 1 or row[3] != row[4]:
                        return {"status": "corrupt", "records": str(records)}
                claims = connection.execute(
                    """
                    SELECT tenant_id, execution_key, run_kind, run_id
                    FROM execution_keys
                    """
                ).fetchall()
                for claim in claims:
                    snapshot = connection.execute(
                        """
                        SELECT tenant_id, payload FROM snapshots
                        WHERE kind=? AND entity_id=?
                        """,
                        (claim["run_kind"], claim["run_id"]),
                    ).fetchone()
                    if snapshot is None or snapshot["tenant_id"] != claim["tenant_id"]:
                        return {"status": "corrupt", "records": str(records)}
                    payload = json.loads(str(snapshot["payload"]))
                    valid_keys = {
                        payload.get("execution_key"),
                        *payload.get("resume_execution_keys", ()),
                    }
                    if claim["execution_key"] not in valid_keys:
                        return {"status": "corrupt", "records": str(records)}
            return {"status": "ok", "records": str(records)}
        except ValueError:
            return {"status": "corrupt", "records": "0"}
        except sqlite3.Error:
            return {"status": "unavailable", "records": "0"}


class SQLiteBackedStore(InMemoryStore):
    """Runtime store with SQLite snapshots and append-only audit streams."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self._journal = SQLiteJournal(path)
        integrity = self._journal.verify_integrity()
        if integrity["status"] != "ok":
            raise PersistenceError(
                f"state database failed startup integrity verification: {integrity['status']}"
            )
        self._restore()

    @property
    def durability_mode(self) -> str:
        return "sqlite-wal"

    def verify_integrity(self) -> dict[str, str]:
        return self._journal.verify_integrity()

    def refresh(self) -> None:
        integrity = self._journal.verify_integrity()
        if integrity["status"] != "ok":
            raise PersistenceError(
                f"state database failed refresh integrity verification: {integrity['status']}"
            )
        self._restore()

    def _restore(self) -> None:
        with self._lock:
            self._artifact_bundles.clear()
            self._sandbox_runs.clear()
            self._sandbox_events = defaultdict(list)
            self._identity_sessions.clear()
            self._identity_events = defaultdict(list)
            self._tasks.clear()
            self._task_events = defaultdict(list)
            self._lifecycle_runs.clear()
            self._lifecycle_signatures.clear()
            self._lifecycle_events = defaultdict(list)
            self._instances.clear()
            self._harness_runs.clear()
            self._harness_events = defaultdict(list)
            self._checkpoints = defaultdict(list)
            self._tool_executions = defaultdict(list)
            self._tool_execution_ledger.clear()
            self._tool_reconciliation_events = defaultdict(list)
            self._memories.clear()
            self._memory_events = defaultdict(list)
            self._memory_reflections.clear()
            self._model_invocations.clear()
            self._model_invocation_events = defaultdict(list)
            self._routing_policies.clear()
            self._routing_events = defaultdict(list)
            self._graph_runs.clear()
            self._graph_events = defaultdict(list)
            self._graph_checkpoints = defaultdict(list)
            self._graph_node_executions = defaultdict(list)
            self._optimization_candidates.clear()
            self._optimization_candidate_events = defaultdict(list)
            self._optimization_evaluations.clear()
            self._optimization_deployments.clear()
            self._optimization_deployment_events = defaultdict(list)
            self._optimization_failure_observations.clear()
            self._release_runs.clear()
            self._release_targets.clear()
            self._release_events = defaultdict(list)
            self._acceptance_dossiers.clear()
            self._acceptance_events = defaultdict(list)
            self._final_distributions.clear()

            for item in self._journal.load_snapshots("artifact_bundle", ArtifactBundle):
                self._artifact_bundles[item.id] = item
            for item in self._journal.load_snapshots("sandbox_run", SandboxRun):
                self._sandbox_runs[item.id] = item
            for item in self._journal.load_events("sandbox_event", SandboxRunEvent):
                self._sandbox_events[item.sandbox_run_id].append(item)
            for item in self._journal.load_snapshots("identity_session", IdentitySession):
                self._identity_sessions[item.id] = item
            for item in self._journal.load_events("identity_event", IdentityAuditEvent):
                self._identity_events[item.tenant_id].append(item)
            for item in self._journal.load_snapshots("task", Task):
                self._tasks[item.id] = item
            for item in self._journal.load_events("task_event", TaskEvent):
                self._task_events[item.task_id].append(item)
            for item in self._journal.load_snapshots("lifecycle_run", LifecycleRun):
                self._lifecycle_runs[item.id] = item
            for item in self._journal.load_snapshots(
                "lifecycle_signature", LifecycleGateSignature
            ):
                self._lifecycle_signatures[item.id] = item
            for item in self._journal.load_events("lifecycle_event", LifecycleEvent):
                self._lifecycle_events[item.lifecycle_run_id].append(item)
            for item in self._journal.load_snapshots("agent_instance", AgentInstance):
                self._instances[item.id] = item
            for item in self._journal.load_snapshots("harness_run", HarnessRun):
                self._harness_runs[item.id] = item
            for item in self._journal.load_events("harness_event", HarnessRunEvent):
                self._harness_events[item.run_id].append(item)
            for item in self._journal.load_snapshots("harness_checkpoint", HarnessCheckpoint):
                self._checkpoints[item.run_id].append(item)
            for item in self._journal.load_snapshots("tool_execution", ToolExecutionRecord):
                self._tool_executions[item.run_id].append(item)
            for item in self._journal.load_snapshots(
                "tool_execution_ledger", ToolExecutionLedgerEntry
            ):
                self._tool_execution_ledger[(item.tenant_id, item.execution_key)] = item
            for item in self._journal.load_events(
                "tool_reconciliation_event", ToolReconciliationEvent
            ):
                self._tool_reconciliation_events[item.ledger_id].append(item)
            for item in self._journal.load_snapshots("memory", MemoryRecord):
                self._memories[item.id] = item
            for item in self._journal.load_events("memory_event", MemoryEvent):
                self._memory_events[item.memory_id].append(item)
            for item in self._journal.load_snapshots(
                "memory_reflection", MemoryReflectionRun
            ):
                self._memory_reflections[item.id] = item
            for item in self._journal.load_snapshots(
                "model_invocation", ModelInvocation
            ):
                self._model_invocations[item.id] = item
            for item in self._journal.load_events(
                "model_invocation_event", ModelInvocationEvent
            ):
                self._model_invocation_events[item.invocation_id].append(item)
            for item in self._journal.load_snapshots("routing_policy", ModelRoutingPolicy):
                self._routing_policies[item.tenant_id] = item
            for item in self._journal.load_events("routing_event", ModelRoutingEvent):
                self._routing_events[item.tenant_id].append(item)
            for item in self._journal.load_snapshots("graph_run", GraphRun):
                self._graph_runs[item.id] = item
            for item in self._journal.load_events("graph_event", GraphEvent):
                self._graph_events[item.graph_run_id].append(item)
            for item in self._journal.load_snapshots("graph_checkpoint", GraphCheckpoint):
                self._graph_checkpoints[item.graph_run_id].append(item)
            for item in self._journal.load_snapshots("graph_node_execution", GraphNodeExecution):
                self._graph_node_executions[item.graph_run_id].append(item)
            for item in self._journal.load_snapshots(
                "optimization_candidate", OptimizationCandidate
            ):
                self._optimization_candidates[item.id] = item
            for item in self._journal.load_events(
                "optimization_candidate_event", OptimizationCandidateEvent
            ):
                self._optimization_candidate_events[item.candidate_id].append(item)
            for item in self._journal.load_snapshots(
                "optimization_evaluation", OptimizationEvaluation
            ):
                self._optimization_evaluations[item.id] = item
            for item in self._journal.load_snapshots(
                "optimization_deployment", OptimizationDeployment
            ):
                self._optimization_deployments[item.id] = item
            for item in self._journal.load_events(
                "optimization_deployment_event", OptimizationDeploymentEvent
            ):
                self._optimization_deployment_events[item.deployment_id].append(item)
            for item in self._journal.load_snapshots(
                "optimization_failure_observation",
                OptimizationFailureObservation,
            ):
                self._optimization_failure_observations[item.id] = item
            for item in self._journal.load_snapshots("release_run", ReleaseRun):
                self._release_runs[item.id] = item
            for item in self._journal.load_snapshots(
                "release_target", ReleaseTargetState
            ):
                self._release_targets[
                    f"{item.tenant_id}:{item.project_id}:{item.target_id}"
                ] = item
            for item in self._journal.load_events("release_event", ReleaseEvent):
                self._release_events[item.release_id].append(item)
            for item in self._journal.load_snapshots(
                "acceptance_dossier", FinalAcceptanceDossier
            ):
                self._acceptance_dossiers[item.id] = item
            for item in self._journal.load_events(
                "acceptance_event", FinalAcceptanceEvent
            ):
                self._acceptance_events[item.dossier_id].append(item)
            for item in self._journal.load_snapshots(
                "final_distribution", FinalDistributionBundle
            ):
                self._final_distributions[item.id] = item

            for values in (
                self._identity_events.values(),
                self._sandbox_events.values(),
                self._task_events.values(),
                self._lifecycle_events.values(),
                self._checkpoints.values(),
                self._tool_executions.values(),
                self._tool_reconciliation_events.values(),
                self._graph_checkpoints.values(),
                self._graph_node_executions.values(),
                self._optimization_candidate_events.values(),
                self._optimization_deployment_events.values(),
                self._model_invocation_events.values(),
                self._release_events.values(),
                self._acceptance_events.values(),
                self._memory_events.values(),
            ):
                for items in values:
                    items.sort(key=lambda item: item.created_at)

    def _persist_or_restore(self, operation: Callable[[], None]) -> None:
        try:
            operation()
        except Exception as error:
            try:
                self._restore()
            except Exception:
                pass
            if isinstance(error, PersistenceError):
                raise
            raise PersistenceError(f"durable state write failed: {error}") from error

    def create_task_with_event(self, task: Task, **kwargs: Any) -> tuple[Task, TaskEvent]:
        saved, event = super().create_task_with_event(task, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "task", saved.id, saved.tenant_id, saved,
                "task_event", saved.id, event,
            )
        )
        return saved, event

    def add_artifact_bundle(self, bundle: ArtifactBundle) -> ArtifactBundle:
        saved = super().add_artifact_bundle(bundle)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "artifact_bundle",
                saved.id,
                saved.tenant_id,
                saved,
                immutable=True,
            )
        )
        return saved

    def add_sandbox_run_with_event(
        self, run: SandboxRun, **kwargs: Any
    ) -> tuple[SandboxRun, SandboxRunEvent]:
        saved, event = super().add_sandbox_run_with_event(run, **kwargs)
        if saved.execution_key is not None:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot_with_execution_claim_and_event(
                    "sandbox_run",
                    saved.id,
                    saved.tenant_id,
                    saved.execution_key,
                    saved,
                    "sandbox_event",
                    saved.id,
                    event,
                )
            )
        else:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot_and_event(
                    "sandbox_run",
                    saved.id,
                    saved.tenant_id,
                    saved,
                    "sandbox_event",
                    saved.id,
                    event,
                )
            )
        return saved, event

    def save_sandbox_run_with_event(
        self, run: SandboxRun, **kwargs: Any
    ) -> tuple[SandboxRun, SandboxRunEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_sandbox_run_with_event(run, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "sandbox_run",
                saved.id,
                saved.tenant_id,
                saved,
                "sandbox_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def add_identity_session_with_event(
        self, session: IdentitySession, **kwargs: Any
    ) -> tuple[IdentitySession, IdentityAuditEvent]:
        saved, event = super().add_identity_session_with_event(session, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "identity_session",
                saved.id,
                saved.tenant_id,
                saved,
                "identity_event",
                saved.tenant_id,
                event,
            )
        )
        return saved, event

    def save_identity_session_with_event(
        self, session: IdentitySession, **kwargs: Any
    ) -> tuple[IdentitySession, IdentityAuditEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_identity_session_with_event(session, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "identity_session",
                saved.id,
                saved.tenant_id,
                saved,
                "identity_event",
                saved.tenant_id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def save_task_with_event(self, task: Task, **kwargs: Any) -> tuple[Task, TaskEvent]:
        saved, event = super().save_task_with_event(task, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "task", saved.id, saved.tenant_id, saved,
                "task_event", saved.id, event,
            )
        )
        return saved, event

    def create_lifecycle_run_with_event(
        self, run: LifecycleRun, **kwargs: Any
    ) -> tuple[LifecycleRun, LifecycleEvent]:
        saved, event = super().create_lifecycle_run_with_event(run, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "lifecycle_run",
                saved.id,
                saved.tenant_id,
                saved,
                "lifecycle_event",
                saved.id,
                event,
            )
        )
        return saved, event

    def save_lifecycle_run_with_event(
        self, run: LifecycleRun, **kwargs: Any
    ) -> tuple[LifecycleRun, LifecycleEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_lifecycle_run_with_event(run, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "lifecycle_run",
                saved.id,
                saved.tenant_id,
                saved,
                "lifecycle_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def save_lifecycle_run_with_signature_and_event(
        self,
        run: LifecycleRun,
        signature: LifecycleGateSignature,
        **kwargs: Any,
    ) -> tuple[LifecycleRun, LifecycleGateSignature, LifecycleEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, saved_signature, event = super().save_lifecycle_run_with_signature_and_event(
            run,
            signature,
            **kwargs,
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshots_and_event(
                "lifecycle_run",
                saved.id,
                saved.tenant_id,
                saved,
                "lifecycle_signature",
                saved_signature.id,
                saved_signature,
                "lifecycle_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, saved_signature, event

    def add_instance(self, instance: AgentInstance) -> AgentInstance:
        saved = super().add_instance(instance)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "agent_instance", saved.id, saved.tenant_id, saved, immutable=True
            )
        )
        return saved

    def add_harness_run(self, run: HarnessRun) -> HarnessRun:
        saved = super().add_harness_run(run)
        if saved.execution_key is not None:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot_with_execution_claim(
                    "harness_run",
                    saved.id,
                    saved.tenant_id,
                    saved.execution_key,
                    saved,
                )
            )
        else:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot(
                    "harness_run", saved.id, saved.tenant_id, saved
                )
            )
        return saved

    def add_model_invocation_with_event(
        self, invocation: ModelInvocation, **kwargs: Any
    ) -> tuple[ModelInvocation, ModelInvocationEvent]:
        saved, event = super().add_model_invocation_with_event(
            invocation, **kwargs
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "model_invocation",
                saved.id,
                saved.tenant_id,
                saved,
                "model_invocation_event",
                saved.id,
                event,
            )
        )
        return saved, event

    def save_model_invocation_with_event(
        self, invocation: ModelInvocation, **kwargs: Any
    ) -> tuple[ModelInvocation, ModelInvocationEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_model_invocation_with_event(
            invocation, **kwargs
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "model_invocation",
                saved.id,
                saved.tenant_id,
                saved,
                "model_invocation_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def save_harness_run(self, run: HarnessRun, **kwargs: Any) -> HarnessRun:
        saved = super().save_harness_run(run, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot("harness_run", saved.id, saved.tenant_id, saved)
        )
        return saved

    def append_harness_event(self, tenant_id: str, run_id: str, **kwargs: Any) -> HarnessRunEvent:
        event = super().append_harness_event(tenant_id, run_id, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.append_event("harness_event", run_id, tenant_id, event)
        )
        return event

    def add_checkpoint(self, checkpoint: HarnessCheckpoint) -> HarnessCheckpoint:
        saved = super().add_checkpoint(checkpoint)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "harness_checkpoint", saved.id, saved.tenant_id, saved, immutable=True
            )
        )
        return saved

    def add_tool_execution(self, record: ToolExecutionRecord) -> ToolExecutionRecord:
        saved = super().add_tool_execution(record)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "tool_execution", saved.id, saved.tenant_id, saved, immutable=True
            )
        )
        return saved

    def add_tool_execution_ledger(
        self, entry: ToolExecutionLedgerEntry
    ) -> ToolExecutionLedgerEntry:
        saved = super().add_tool_execution_ledger(entry)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_with_execution_claim(
                "tool_execution_ledger",
                saved.id,
                saved.tenant_id,
                saved.execution_key,
                saved,
            )
        )
        return saved

    def save_tool_execution_ledger(
        self, entry: ToolExecutionLedgerEntry, **kwargs: Any
    ) -> ToolExecutionLedgerEntry:
        saved = super().save_tool_execution_ledger(entry, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "tool_execution_ledger", saved.id, saved.tenant_id, saved
            )
        )
        return saved

    def reconcile_tool_execution_ledger(
        self, entry: ToolExecutionLedgerEntry, **kwargs: Any
    ) -> tuple[ToolExecutionLedgerEntry, ToolReconciliationEvent, bool]:
        expected_version = int(kwargs["expected_version"])
        saved, event, created = super().reconcile_tool_execution_ledger(
            entry, **kwargs
        )
        if not created:
            return saved, event, False
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "tool_execution_ledger",
                saved.id,
                saved.tenant_id,
                saved,
                "tool_reconciliation_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event, True

    def add_memory(self, memory: MemoryRecord) -> MemoryRecord:
        saved = super().add_memory(memory)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot("memory", saved.id, saved.tenant_id, saved)
        )
        return saved

    def save_memory(self, memory: MemoryRecord, **kwargs: Any) -> MemoryRecord:
        saved = super().save_memory(memory, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot("memory", saved.id, saved.tenant_id, saved)
        )
        return saved

    def add_memory_with_event(
        self, memory: MemoryRecord, **kwargs: Any
    ) -> tuple[MemoryRecord, MemoryEvent]:
        saved, event = super().add_memory_with_event(memory, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "memory",
                saved.id,
                saved.tenant_id,
                saved,
                "memory_event",
                saved.id,
                event,
            )
        )
        return saved, event

    def save_memory_with_event(
        self, memory: MemoryRecord, **kwargs: Any
    ) -> tuple[MemoryRecord, MemoryEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_memory_with_event(memory, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "memory",
                saved.id,
                saved.tenant_id,
                saved,
                "memory_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def supersede_memories(
        self,
        candidate: MemoryRecord,
        prior: MemoryRecord,
        **kwargs: Any,
    ) -> tuple[MemoryRecord, MemoryRecord, MemoryEvent]:
        expected_candidate_version = int(kwargs["expected_candidate_version"])
        expected_prior_version = int(kwargs["expected_prior_version"])
        saved_candidate, saved_prior, event = super().supersede_memories(
            candidate,
            prior,
            **kwargs,
        )
        self._persist_or_restore(
            lambda: self._journal.write_mutable_snapshots_and_event(
                "memory",
                saved_candidate.id,
                saved_candidate.tenant_id,
                saved_candidate,
                "memory",
                saved_prior.id,
                saved_prior,
                "memory_event",
                saved_candidate.id,
                event,
                expected_primary_version=expected_candidate_version,
                expected_related_version=expected_prior_version,
            )
        )
        return saved_candidate, saved_prior, event

    def add_memory_reflection(
        self, reflection: MemoryReflectionRun
    ) -> MemoryReflectionRun:
        saved = super().add_memory_reflection(reflection)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "memory_reflection",
                saved.id,
                saved.tenant_id,
                saved,
                immutable=True,
            )
        )
        return saved

    def save_routing_policy(self, policy: ModelRoutingPolicy) -> ModelRoutingPolicy:
        saved = super().save_routing_policy(policy)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "routing_policy", saved.tenant_id, saved.tenant_id, saved
            )
        )
        return saved

    def append_routing_event(self, tenant_id: str, **kwargs: Any) -> ModelRoutingEvent:
        event = super().append_routing_event(tenant_id, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.append_event("routing_event", tenant_id, tenant_id, event)
        )
        return event

    def add_graph_run(self, run: GraphRun) -> GraphRun:
        saved = super().add_graph_run(run)
        if saved.execution_key is not None:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot_with_execution_claim(
                    "graph_run",
                    saved.id,
                    saved.tenant_id,
                    saved.execution_key,
                    saved,
                )
            )
        else:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot(
                    "graph_run", saved.id, saved.tenant_id, saved
                )
            )
        return saved

    def save_graph_run(self, run: GraphRun, **kwargs: Any) -> GraphRun:
        current = self.get_graph_run(run.tenant_id, run.id)
        new_keys = tuple(
            key for key in run.resume_execution_keys if key not in current.resume_execution_keys
        )
        saved = super().save_graph_run(run, **kwargs)
        if new_keys:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot_with_execution_claims(
                    "graph_run",
                    saved.id,
                    saved.tenant_id,
                    new_keys,
                    saved,
                )
            )
        else:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot(
                    "graph_run", saved.id, saved.tenant_id, saved
                )
            )
        return saved

    def append_graph_event(self, tenant_id: str, run_id: str, **kwargs: Any) -> GraphEvent:
        event = super().append_graph_event(tenant_id, run_id, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.append_event("graph_event", run_id, tenant_id, event)
        )
        return event

    def add_graph_checkpoint(self, checkpoint: GraphCheckpoint) -> GraphCheckpoint:
        saved = super().add_graph_checkpoint(checkpoint)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "graph_checkpoint", saved.id, saved.tenant_id, saved, immutable=True
            )
        )
        return saved

    def add_graph_node_execution(self, execution: GraphNodeExecution) -> GraphNodeExecution:
        saved = super().add_graph_node_execution(execution)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "graph_node_execution", saved.id, saved.tenant_id, saved, immutable=True
            )
        )
        return saved

    def add_optimization_candidate_with_event(
        self, candidate: OptimizationCandidate, **kwargs: Any
    ) -> tuple[OptimizationCandidate, OptimizationCandidateEvent]:
        saved, event = super().add_optimization_candidate_with_event(
            candidate, **kwargs
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "optimization_candidate",
                saved.id,
                saved.tenant_id,
                saved,
                "optimization_candidate_event",
                saved.id,
                event,
            )
        )
        return saved, event

    def add_optimization_failure_observation(
        self, observation: OptimizationFailureObservation
    ) -> OptimizationFailureObservation:
        saved = super().add_optimization_failure_observation(observation)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "optimization_failure_observation",
                saved.id,
                saved.tenant_id,
                saved,
                immutable=True,
            )
        )
        return saved

    def save_optimization_candidate_with_evaluation_and_event(
        self,
        candidate: OptimizationCandidate,
        evaluation: OptimizationEvaluation,
        **kwargs: Any,
    ) -> tuple[OptimizationCandidate, OptimizationEvaluation, OptimizationCandidateEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, saved_evaluation, event = (
            super().save_optimization_candidate_with_evaluation_and_event(
                candidate,
                evaluation,
                **kwargs,
            )
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshots_and_event(
                "optimization_candidate",
                saved.id,
                saved.tenant_id,
                saved,
                "optimization_evaluation",
                saved_evaluation.id,
                saved_evaluation,
                "optimization_candidate_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, saved_evaluation, event

    def save_optimization_candidate_with_event(
        self, candidate: OptimizationCandidate, **kwargs: Any
    ) -> tuple[OptimizationCandidate, OptimizationCandidateEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_optimization_candidate_with_event(
            candidate, **kwargs
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "optimization_candidate",
                saved.id,
                saved.tenant_id,
                saved,
                "optimization_candidate_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def promote_optimization_candidate(
        self,
        candidate: OptimizationCandidate,
        deployment: OptimizationDeployment,
        **kwargs: Any,
    ) -> tuple[OptimizationCandidate, OptimizationDeployment, OptimizationCandidateEvent]:
        expected_candidate_version = int(kwargs["expected_candidate_version"])
        expected_deployment_version = kwargs["expected_deployment_version"]
        saved_candidate, saved_deployment, event = (
            super().promote_optimization_candidate(
                candidate,
                deployment,
                **kwargs,
            )
        )
        self._persist_or_restore(
            lambda: self._journal.write_mutable_snapshots_and_event(
                "optimization_candidate",
                saved_candidate.id,
                saved_candidate.tenant_id,
                saved_candidate,
                "optimization_deployment",
                saved_deployment.id,
                saved_deployment,
                "optimization_candidate_event",
                saved_candidate.id,
                event,
                expected_primary_version=expected_candidate_version,
                expected_related_version=expected_deployment_version,
            )
        )
        return saved_candidate, saved_deployment, event

    def save_optimization_deployment_with_event(
        self, deployment: OptimizationDeployment, **kwargs: Any
    ) -> tuple[OptimizationDeployment, OptimizationDeploymentEvent]:
        expected_version = int(kwargs["expected_version"])
        candidate = kwargs.get("candidate")
        expected_candidate_version = kwargs.get("expected_candidate_version")
        saved, event = super().save_optimization_deployment_with_event(
            deployment, **kwargs
        )
        if candidate is None:
            self._persist_or_restore(
                lambda: self._journal.write_snapshot_and_event(
                    "optimization_deployment",
                    saved.id,
                    saved.tenant_id,
                    saved,
                    "optimization_deployment_event",
                    saved.id,
                    event,
                    expected_version=expected_version,
                )
            )
        else:
            self._persist_or_restore(
                lambda: self._journal.write_mutable_snapshots_and_event(
                    "optimization_deployment",
                    saved.id,
                    saved.tenant_id,
                    saved,
                    "optimization_candidate",
                    candidate.id,
                    candidate,
                    "optimization_deployment_event",
                    saved.id,
                    event,
                    expected_primary_version=expected_version,
                    expected_related_version=int(expected_candidate_version),
                )
            )
        return saved, event

    def add_release_with_event(
        self, release: ReleaseRun, **kwargs: Any
    ) -> tuple[ReleaseRun, ReleaseEvent]:
        saved, event = super().add_release_with_event(release, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "release_run",
                saved.id,
                saved.tenant_id,
                saved,
                "release_event",
                saved.id,
                event,
            )
        )
        return saved, event

    def save_release_with_event(
        self, release: ReleaseRun, **kwargs: Any
    ) -> tuple[ReleaseRun, ReleaseEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_release_with_event(release, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "release_run",
                saved.id,
                saved.tenant_id,
                saved,
                "release_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def activate_release(
        self,
        release: ReleaseRun,
        target: ReleaseTargetState,
        **kwargs: Any,
    ) -> tuple[ReleaseRun, ReleaseTargetState, ReleaseEvent]:
        expected_release_version = int(kwargs["expected_release_version"])
        expected_target_version = kwargs["expected_target_version"]
        saved_release, saved_target, event = super().activate_release(
            release,
            target,
            **kwargs,
        )
        self._persist_or_restore(
            lambda: self._journal.write_mutable_snapshots_and_event(
                "release_run",
                saved_release.id,
                saved_release.tenant_id,
                saved_release,
                "release_target",
                saved_target.id,
                saved_target,
                "release_event",
                saved_release.id,
                event,
                expected_primary_version=expected_release_version,
                expected_related_version=expected_target_version,
            )
        )
        return saved_release, saved_target, event

    def add_acceptance_dossier_with_event(
        self, dossier: FinalAcceptanceDossier, **kwargs: Any
    ) -> tuple[FinalAcceptanceDossier, FinalAcceptanceEvent]:
        saved, event = super().add_acceptance_dossier_with_event(dossier, **kwargs)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "acceptance_dossier",
                saved.id,
                saved.tenant_id,
                saved,
                "acceptance_event",
                saved.id,
                event,
            )
        )
        return saved, event

    def save_acceptance_dossier_with_event(
        self, dossier: FinalAcceptanceDossier, **kwargs: Any
    ) -> tuple[FinalAcceptanceDossier, FinalAcceptanceEvent]:
        expected_version = int(kwargs["expected_version"])
        saved, event = super().save_acceptance_dossier_with_event(
            dossier, **kwargs
        )
        self._persist_or_restore(
            lambda: self._journal.write_snapshot_and_event(
                "acceptance_dossier",
                saved.id,
                saved.tenant_id,
                saved,
                "acceptance_event",
                saved.id,
                event,
                expected_version=expected_version,
            )
        )
        return saved, event

    def add_final_distribution(
        self, distribution: FinalDistributionBundle
    ) -> FinalDistributionBundle:
        saved = super().add_final_distribution(distribution)
        self._persist_or_restore(
            lambda: self._journal.write_snapshot(
                "final_distribution",
                saved.id,
                saved.tenant_id,
                saved,
                immutable=True,
            )
        )
        return saved
