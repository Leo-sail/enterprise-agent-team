from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import ctypes
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

from .artifacts import ArtifactService
from .domain import (
    ArtifactKind,
    SandboxProfile,
    SandboxRun,
    SandboxRunCancel,
    SandboxRunCreate,
    SandboxRunEvent,
    SandboxRunKind,
    SandboxRunStatus,
    SandboxWorkPayload,
    WorkItemCreate,
    WorkItemType,
    new_id,
    utc_now,
)
from .errors import ConflictError, PersistenceError, PolicyViolationError
from .settings import Settings
from .store import InMemoryStore
from .work_queue import WorkQueueBackend


BUILD_PROFILE_ID = "python-compile-v1"
TEST_PROFILE_ID = "python-pytest-v1"
_TERMINAL_STATUSES = {
    SandboxRunStatus.PASSED,
    SandboxRunStatus.FAILED,
    SandboxRunStatus.TIMED_OUT,
    SandboxRunStatus.CANCELLED,
    SandboxRunStatus.INFRASTRUCTURE_ERROR,
}


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical_sha256(value: object) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return _sha256(payload)


def _sandbox_literal(value: Path | str) -> str:
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


class SandboxService:
    """Runs verified source Bundles in disposable, network-denied macOS sandboxes."""

    def __init__(
        self,
        settings: Settings,
        store: InMemoryStore,
        artifacts: ArtifactService,
        queue: WorkQueueBackend,
    ) -> None:
        self._settings = settings
        self._store = store
        self._artifacts = artifacts
        self._queue = queue
        self._python_link = Path(sys.executable).absolute()
        self._python_real = self._python_link.resolve()
        self._venv_root = Path(sys.prefix).resolve()
        self._runtime_root = Path(sys.base_prefix).resolve()
        bundled_vendor = (
            Path(__file__).resolve().parents[2]
            / "vendor"
            / f"cp{sys.version_info.major}{sys.version_info.minor}"
        )
        self._bundled_vendor = bundled_vendor if bundled_vendor.is_dir() else None
        python_exec_candidates = (
            self._python_link,
            self._python_real,
            Path(getattr(sys, "_base_executable", sys.executable)).absolute(),
            self._runtime_root
            / "Resources"
            / "Python.app"
            / "Contents"
            / "MacOS"
            / "Python",
        )
        self._python_exec_allowlist = tuple(
            dict.fromkeys(
                path
                for path in python_exec_candidates
                if path.is_file() and os.access(path, os.X_OK)
            )
        )
        configured_root = settings.sandbox_root_path
        if configured_root is None:
            configured_root = Path(
                tempfile.mkdtemp(prefix="agent-platform-sandboxes-")
            )
        self._root = configured_root.resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self._root.chmod(0o700)
        self._profiles = {
            BUILD_PROFILE_ID: SandboxProfile(
                id=BUILD_PROFILE_ID,
                version="1.0.0",
                kind=SandboxRunKind.BUILD,
                command=("python", "-m", "compileall", "-q", "src", "tests"),
                timeout_seconds=settings.sandbox_max_timeout_seconds,
                max_output_bytes=settings.sandbox_max_output_bytes,
                max_processes=settings.sandbox_max_processes,
                network_access=False,
                description=(
                    "Compile Python application and test sources inside a disposable "
                    "network-denied workspace."
                ),
            ),
            TEST_PROFILE_ID: SandboxProfile(
                id=TEST_PROFILE_ID,
                version="1.0.0",
                kind=SandboxRunKind.TEST,
                command=(
                    "python",
                    "-m",
                    "pytest",
                    "-p",
                    "no:cacheprovider",
                    "-q",
                ),
                timeout_seconds=settings.sandbox_max_timeout_seconds,
                max_output_bytes=settings.sandbox_max_output_bytes,
                max_processes=settings.sandbox_max_processes,
                network_access=False,
                description=(
                    "Execute the fixed Python test suite inside a disposable "
                    "network-denied workspace."
                ),
            ),
        }

    @property
    def durability_mode(self) -> str:
        return self._store.durability_mode

    @property
    def isolation_mode(self) -> str:
        if self._host_sandbox_active:
            return "codex-seatbelt-inherited"
        return "macos-sandbox-exec" if self.available else "unavailable"

    @property
    def available(self) -> bool:
        return (
            self._settings.sandbox_execution_enabled
            and platform.system() == "Darwin"
            and (
                self._host_sandbox_active
                or (
                    self._settings.sandbox_exec_path.is_file()
                    and os.access(self._settings.sandbox_exec_path, os.X_OK)
                )
            )
        )

    @property
    def _host_sandbox_active(self) -> bool:
        return (
            os.environ.get("CODEX_SANDBOX") == "seatbelt"
            and os.environ.get("CODEX_SANDBOX_NETWORK_DISABLED") == "1"
            and os.environ.get("CODEX_PERMISSION_PROFILE") in {
                ":workspace",
                "workspace-write",
            }
        )

    def profiles(self) -> tuple[SandboxProfile, ...]:
        return tuple(self._profiles[key] for key in sorted(self._profiles))

    def get(self, tenant_id: str, run_id: str) -> SandboxRun:
        return self._store.get_sandbox_run(tenant_id, run_id)

    def list(
        self,
        tenant_id: str,
        *,
        task_id: str | None = None,
        kind: SandboxRunKind | None = None,
    ) -> tuple[SandboxRun, ...]:
        runs = self._store.list_sandbox_runs(tenant_id, task_id=task_id)
        if kind is None:
            return runs
        return tuple(run for run in runs if run.kind == kind)

    def events(self, tenant_id: str, run_id: str) -> tuple[SandboxRunEvent, ...]:
        return self._store.list_sandbox_run_events(tenant_id, run_id)

    def submit(
        self,
        tenant_id: str,
        request: SandboxRunCreate,
        requested_by: str,
    ) -> SandboxRun:
        run = self._create(tenant_id, request, requested_by)
        if run.status in _TERMINAL_STATUSES:
            return run
        return self._ensure_queue_item(run, requested_by)

    def run_immediately(
        self,
        tenant_id: str,
        request: SandboxRunCreate,
        requested_by: str,
        worker_id: str,
    ) -> SandboxRun:
        run = self._create(tenant_id, request, requested_by)
        if run.status in _TERMINAL_STATUSES:
            return run
        return self.execute(tenant_id, run.id, worker_id)

    def execute(self, tenant_id: str, run_id: str, worker_id: str) -> SandboxRun:
        if not self.available:
            raise PolicyViolationError(
                "enforced sandbox execution is unavailable; unsafe fallback is disabled"
            )
        baseline_process_count = self._process_count_for_current_user()
        current = self.get(tenant_id, run_id)
        if current.status in _TERMINAL_STATUSES:
            return current
        if current.status == SandboxRunStatus.CANCELLING:
            return self._cancel_without_process(current, worker_id)
        if current.status == SandboxRunStatus.RUNNING:
            current = self._save(
                current,
                status=SandboxRunStatus.INTERRUPTED,
                worker_id=None,
                heartbeat_at=None,
                termination_reason="A leased retry recovered an interrupted sandbox attempt.",
                event_type="sandbox.attempt_interrupted",
                actor_id=worker_id,
                event_payload={"attempt": current.attempt},
            )
        if current.status not in {
            SandboxRunStatus.QUEUED,
            SandboxRunStatus.INTERRUPTED,
        }:
            raise PolicyViolationError(
                f"sandbox run cannot execute from status: {current.status}"
            )

        started_at = utc_now()
        current = self._save(
            current,
            status=SandboxRunStatus.RUNNING,
            attempt=current.attempt + 1,
            worker_id=worker_id,
            exit_code=None,
            termination_reason=None,
            stdout_sha256=None,
            stderr_sha256=None,
            stdout_bytes=0,
            stderr_bytes=0,
            stdout_excerpt="",
            stderr_excerpt="",
            evidence_sha256=None,
            sandbox_workspace_sha256=None,
            cleanup_completed=False,
            heartbeat_at=started_at,
            started_at=started_at,
            finished_at=None,
            cleaned_at=None,
            event_type="sandbox.started",
            actor_id=worker_id,
            event_payload={
                "attempt": current.attempt + 1,
                "profile_id": current.profile_id,
                "timeout_seconds": current.timeout_seconds,
            },
        )
        sandbox_root: Path | None = None
        process: subprocess.Popen[bytes] | None = None
        termination_reason: str | None = None
        forced_status: SandboxRunStatus | None = None
        exit_code: int | None = None
        stdout = b""
        stderr = b""
        try:
            sandbox_root, worktree = self._prepare_workspace(current)
            workspace_sha256 = _canonical_sha256(
                {
                    "run_id": current.id,
                    "attempt": current.attempt,
                    "bundle_sha256": current.source_bundle_sha256,
                    "path_name": sandbox_root.name,
                }
            )
            current = self._save(
                current,
                sandbox_workspace_sha256=workspace_sha256,
                event_type="sandbox.workspace_prepared",
                actor_id=worker_id,
                event_payload={
                    "workspace_sha256": workspace_sha256,
                    "source_bundle_sha256": current.source_bundle_sha256,
                },
            )
            stdout_path = sandbox_root / "stdout.log"
            stderr_path = sandbox_root / "stderr.log"
            command = self._command_for(current.profile_id)
            environment = self._environment(sandbox_root, worktree)
            sandbox_profile = self._sandbox_profile(sandbox_root)
            per_stream_limit = max(512, current.max_output_bytes // 2)
            with stdout_path.open("wb") as stdout_stream, stderr_path.open(
                "wb"
            ) as stderr_stream:
                launch_command = (
                    list(command)
                    if self._host_sandbox_active
                    else [
                        str(self._settings.sandbox_exec_path),
                        "-p",
                        sandbox_profile,
                        *command,
                    ]
                )
                process = subprocess.Popen(
                    launch_command,
                    cwd=worktree,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=stdout_stream,
                    stderr=stderr_stream,
                    start_new_session=True,
                    close_fds=True,
                    preexec_fn=self._resource_limiter(
                        current,
                        per_stream_limit,
                        baseline_process_count,
                    ),
                )
                deadline = time.monotonic() + current.timeout_seconds
                next_heartbeat = time.monotonic()
                while True:
                    exit_code = process.poll()
                    if exit_code is not None:
                        break
                    now = time.monotonic()
                    if now >= deadline:
                        forced_status = SandboxRunStatus.TIMED_OUT
                        termination_reason = (
                            f"Sandbox exceeded {current.timeout_seconds} seconds."
                        )
                        self._terminate_process_group(process)
                        exit_code = process.wait(timeout=5)
                        break
                    if now >= next_heartbeat:
                        self._store.refresh()
                        observed = self.get(tenant_id, current.id)
                        if observed.status == SandboxRunStatus.CANCELLING:
                            current = observed
                            forced_status = SandboxRunStatus.CANCELLED
                            termination_reason = observed.cancellation_reason or (
                                "Sandbox cancellation was requested."
                            )
                            self._terminate_process_group(process)
                            exit_code = process.wait(timeout=5)
                            break
                        current = self._save(
                            observed,
                            heartbeat_at=utc_now(),
                            event_type="sandbox.heartbeat",
                            actor_id=worker_id,
                            event_payload={"attempt": observed.attempt},
                        )
                        next_heartbeat = (
                            now + self._settings.sandbox_heartbeat_interval_seconds
                        )
                    time.sleep(0.05)
            stdout = stdout_path.read_bytes()
            stderr = stderr_path.read_bytes()
            if len(stdout) >= per_stream_limit or len(stderr) >= per_stream_limit:
                forced_status = SandboxRunStatus.FAILED
                termination_reason = "Sandbox output exceeded the per-stream byte limit."
            if len(stdout) + len(stderr) > current.max_output_bytes:
                forced_status = SandboxRunStatus.FAILED
                termination_reason = "Sandbox output exceeded the configured byte limit."
                stdout, stderr = self._truncate_output(
                    stdout, stderr, current.max_output_bytes
                )
            verification = self._artifacts.verify(tenant_id, current.bundle_id)
            if not verification.valid:
                forced_status = SandboxRunStatus.INFRASTRUCTURE_ERROR
                termination_reason = (
                    "Source Bundle failed immutable verification after sandbox execution."
                )
            if forced_status is None:
                if exit_code == 0:
                    forced_status = SandboxRunStatus.PASSED
                    termination_reason = "Fixed sandbox profile completed successfully."
                else:
                    forced_status = SandboxRunStatus.FAILED
                    if exit_code == -getattr(signal, "SIGXFSZ", signal.SIGTERM):
                        termination_reason = (
                            "Sandbox output exceeded the per-stream byte limit."
                        )
                    else:
                        termination_reason = (
                            f"Fixed sandbox profile exited with code {exit_code}."
                        )
        except Exception as error:
            if process is not None and process.poll() is None:
                self._terminate_process_group(process)
            forced_status = SandboxRunStatus.INFRASTRUCTURE_ERROR
            termination_reason = f"Sandbox infrastructure error: {error}"
        finally:
            cleanup_completed = False
            cleaned_at = None
            if sandbox_root is not None:
                try:
                    self._remove_tree(sandbox_root)
                    cleanup_completed = True
                    cleaned_at = utc_now()
                except OSError as error:
                    forced_status = SandboxRunStatus.INFRASTRUCTURE_ERROR
                    termination_reason = f"Sandbox cleanup failed: {error}"
            else:
                cleanup_completed = True
                cleaned_at = utc_now()

        current = self.get(tenant_id, current.id)
        if current.status == SandboxRunStatus.CANCELLING:
            forced_status = SandboxRunStatus.CANCELLED
            termination_reason = current.cancellation_reason or termination_reason
        finished_at = utc_now()
        stdout_hash = _sha256(stdout)
        stderr_hash = _sha256(stderr)
        evidence = {
            "schema_version": "1.0.0",
            "sandbox_run_id": current.id,
            "bundle_id": current.bundle_id,
            "source_bundle_sha256": current.source_bundle_sha256,
            "kind": current.kind.value,
            "profile_id": current.profile_id,
            "profile_version": current.profile_version,
            "command": list(current.command),
            "attempt": current.attempt,
            "status": (forced_status or SandboxRunStatus.INFRASTRUCTURE_ERROR).value,
            "exit_code": exit_code,
            "stdout_sha256": stdout_hash,
            "stderr_sha256": stderr_hash,
            "stdout_bytes": len(stdout),
            "stderr_bytes": len(stderr),
            "network_disabled": True,
            "isolation_mode": self.isolation_mode,
            "filesystem_isolated": True,
            "command_restricted": True,
            "environment_sanitized": True,
            "cleanup_completed": cleanup_completed,
            "started_at": current.started_at,
            "finished_at": finished_at,
        }
        return self._save(
            current,
            status=forced_status or SandboxRunStatus.INFRASTRUCTURE_ERROR,
            worker_id=worker_id,
            exit_code=exit_code,
            termination_reason=termination_reason,
            stdout_sha256=stdout_hash,
            stderr_sha256=stderr_hash,
            stdout_bytes=len(stdout),
            stderr_bytes=len(stderr),
            stdout_excerpt=self._excerpt(stdout),
            stderr_excerpt=self._excerpt(stderr),
            evidence_sha256=_canonical_sha256(evidence),
            cleanup_completed=cleanup_completed,
            heartbeat_at=finished_at,
            finished_at=finished_at,
            cleaned_at=cleaned_at,
            event_type="sandbox.finished",
            actor_id=worker_id,
            event_payload={
                "status": (forced_status or SandboxRunStatus.INFRASTRUCTURE_ERROR).value,
                "exit_code": exit_code,
                "evidence_sha256": _canonical_sha256(evidence),
                "cleanup_completed": cleanup_completed,
            },
        )

    def cancel(
        self,
        tenant_id: str,
        run_id: str,
        request: SandboxRunCancel,
        actor_id: str,
    ) -> SandboxRun:
        current = self.get(tenant_id, run_id)
        if current.status in _TERMINAL_STATUSES:
            return current
        if current.status in {SandboxRunStatus.QUEUED, SandboxRunStatus.INTERRUPTED}:
            return self._cancel_without_process(current, actor_id, request.reason)
        if current.status == SandboxRunStatus.CANCELLING:
            return current
        if current.status != SandboxRunStatus.RUNNING:
            raise PolicyViolationError(
                f"sandbox run cannot be cancelled from status: {current.status}"
            )
        return self._save(
            current,
            status=SandboxRunStatus.CANCELLING,
            cancellation_requested_by=actor_id,
            cancellation_reason=request.reason,
            event_type="sandbox.cancellation_requested",
            actor_id=actor_id,
            event_payload={"reason": request.reason},
        )

    def latest_passing_run(
        self, tenant_id: str, bundle_id: str, kind: SandboxRunKind
    ) -> SandboxRun | None:
        bundle = self._artifacts.get(tenant_id, bundle_id)
        matches = [
            run
            for run in self.list(tenant_id, task_id=bundle.task_id, kind=kind)
            if run.bundle_id == bundle.id
            and run.source_bundle_sha256 == bundle.bundle_sha256
            and run.status == SandboxRunStatus.PASSED
            and run.cleanup_completed
            and run.evidence_sha256 is not None
        ]
        return matches[-1] if matches else None

    def latest_passing_build(
        self, tenant_id: str, bundle_id: str
    ) -> SandboxRun | None:
        return self.latest_passing_run(tenant_id, bundle_id, SandboxRunKind.BUILD)

    def latest_passing_test(
        self, tenant_id: str, bundle_id: str
    ) -> SandboxRun | None:
        return self.latest_passing_run(tenant_id, bundle_id, SandboxRunKind.TEST)

    def recover(self) -> tuple[SandboxRun, ...]:
        """Recover stale attempts and repair queued-run enqueue gaps after restart."""
        recovered: list[SandboxRun] = []
        cutoff = utc_now() - timedelta(
            seconds=self._settings.sandbox_recovery_stale_seconds
        )
        for run in self._store.list_all_sandbox_runs():
            current = run
            heartbeat = current.heartbeat_at or current.updated_at
            if current.status == SandboxRunStatus.CANCELLING and heartbeat <= cutoff:
                current = self._cancel_without_process(
                    current,
                    "sandbox-recovery",
                    current.cancellation_reason or "Recovered a stale cancellation.",
                )
                recovered.append(current)
                continue
            if current.status == SandboxRunStatus.RUNNING and heartbeat <= cutoff:
                self._cleanup_run_directories(current)
                current = self._save(
                    current,
                    status=SandboxRunStatus.INTERRUPTED,
                    worker_id=None,
                    heartbeat_at=None,
                    termination_reason="Recovered a stale sandbox attempt after restart.",
                    event_type="sandbox.recovered",
                    actor_id="sandbox-recovery",
                    event_payload={"attempt": current.attempt},
                )
                recovered.append(current)
            if current.status in {
                SandboxRunStatus.QUEUED,
                SandboxRunStatus.INTERRUPTED,
            }:
                ensured = self._ensure_queue_item(current, "sandbox-recovery")
                if ensured != current:
                    recovered.append(ensured)
        return tuple(recovered)

    def _create(
        self,
        tenant_id: str,
        request: SandboxRunCreate,
        requested_by: str,
    ) -> SandboxRun:
        profile = self._profiles.get(request.profile_id)
        if profile is None:
            raise PolicyViolationError(
                f"sandbox profile is not allowlisted: {request.profile_id}"
            )
        timeout = request.timeout_seconds or self._settings.sandbox_default_timeout_seconds
        if timeout > profile.timeout_seconds:
            raise PolicyViolationError(
                f"sandbox timeout exceeds profile limit: {profile.timeout_seconds}"
            )
        bundle = self._artifacts.get(tenant_id, request.bundle_id)
        if bundle.kind != ArtifactKind.SOURCE_BUNDLE:
            raise PolicyViolationError("sandbox execution requires a source Bundle")
        verification = self._artifacts.verify(tenant_id, bundle.id)
        if not verification.valid:
            raise PersistenceError(
                f"source Bundle failed verification: {verification.errors}"
            )
        if request.execution_key is not None:
            existing = self._store.find_sandbox_run_by_execution_key(
                tenant_id, request.execution_key
            )
            if existing is not None:
                if (
                    existing.bundle_id != bundle.id
                    or existing.profile_id != profile.id
                    or existing.timeout_seconds != timeout
                ):
                    raise ConflictError(
                        "sandbox execution key was reused for a different command"
                    )
                return existing
        run = SandboxRun(
            id=new_id("sandbox"),
            tenant_id=tenant_id,
            project_id=bundle.project_id,
            task_id=bundle.task_id,
            bundle_id=bundle.id,
            source_bundle_sha256=bundle.bundle_sha256,
            kind=profile.kind,
            profile_id=profile.id,
            profile_version=profile.version,
            command=profile.command,
            timeout_seconds=timeout,
            max_output_bytes=profile.max_output_bytes,
            max_processes=profile.max_processes,
            execution_key=request.execution_key,
            requested_by=requested_by,
        )
        try:
            saved, _ = self._store.add_sandbox_run_with_event(
                run,
                event_type="sandbox.queued",
                actor_id=requested_by,
                payload={
                    "bundle_id": bundle.id,
                    "source_bundle_sha256": bundle.bundle_sha256,
                    "profile_id": profile.id,
                    "profile_version": profile.version,
                    "timeout_seconds": timeout,
                },
            )
            return saved
        except (ConflictError, PersistenceError) as error:
            self._store.refresh()
            if request.execution_key is not None:
                existing = self._store.find_sandbox_run_by_execution_key(
                    tenant_id, request.execution_key
                )
                if existing is not None:
                    return existing
            raise error

    def _ensure_queue_item(self, run: SandboxRun, actor_id: str) -> SandboxRun:
        item = self._queue.create(
            run.tenant_id,
            WorkItemCreate(
                project_id=run.project_id,
                work_type=WorkItemType.SANDBOX_RUN,
                aggregate_id=run.id,
                payload=SandboxWorkPayload(run_id=run.id).model_dump(mode="json"),
                idempotency_key=f"sandbox-run:{run.id}",
                max_attempts=3,
            ),
        )
        current = self.get(run.tenant_id, run.id)
        if current.work_item_id == item.id:
            return current
        if current.work_item_id is not None and current.work_item_id != item.id:
            raise ConflictError("sandbox run is linked to a different Work Item")
        return self._save(
            current,
            work_item_id=item.id,
            event_type="sandbox.enqueued",
            actor_id=actor_id,
            event_payload={"work_item_id": item.id},
        )

    def _save(
        self,
        current: SandboxRun,
        *,
        event_type: str,
        actor_id: str,
        event_payload: dict[str, Any],
        **changes: Any,
    ) -> SandboxRun:
        updated = current.model_copy(
            update={
                **changes,
                "version": current.version + 1,
                "updated_at": utc_now(),
            }
        )
        saved, _ = self._store.save_sandbox_run_with_event(
            updated,
            expected_version=current.version,
            event_type=event_type,
            actor_id=actor_id,
            payload=event_payload,
        )
        return saved

    def _cancel_without_process(
        self,
        current: SandboxRun,
        actor_id: str,
        reason: str = "Sandbox was cancelled before process execution.",
    ) -> SandboxRun:
        finished_at = utc_now()
        stdout_hash = _sha256(b"")
        stderr_hash = _sha256(b"")
        evidence = {
            "sandbox_run_id": current.id,
            "bundle_id": current.bundle_id,
            "status": SandboxRunStatus.CANCELLED.value,
            "attempt": current.attempt,
            "stdout_sha256": stdout_hash,
            "stderr_sha256": stderr_hash,
            "cleanup_completed": True,
        }
        return self._save(
            current,
            status=SandboxRunStatus.CANCELLED,
            worker_id=current.worker_id,
            termination_reason=reason,
            stdout_sha256=stdout_hash,
            stderr_sha256=stderr_hash,
            evidence_sha256=_canonical_sha256(evidence),
            cleanup_completed=True,
            cancellation_requested_by=current.cancellation_requested_by or actor_id,
            cancellation_reason=current.cancellation_reason or reason,
            heartbeat_at=finished_at,
            finished_at=finished_at,
            cleaned_at=finished_at,
            event_type="sandbox.cancelled",
            actor_id=actor_id,
            event_payload={"reason": reason, "attempt": current.attempt},
        )

    def _prepare_workspace(self, run: SandboxRun) -> tuple[Path, Path]:
        verification = self._artifacts.verify(run.tenant_id, run.bundle_id)
        if not verification.valid:
            raise PersistenceError(
                f"source Bundle failed verification: {verification.errors}"
            )
        bundle = self._artifacts.get(run.tenant_id, run.bundle_id)
        project_root = (
            self._root
            / "projects"
            / _sha256(run.tenant_id.encode("utf-8"))[:24]
            / _sha256(run.project_id.encode("utf-8"))[:32]
        )
        project_root.mkdir(parents=True, exist_ok=True)
        project_root.chmod(0o700)
        sandbox_root = project_root / f"{run.id}-attempt-{run.attempt}"
        if sandbox_root.exists():
            self._remove_tree(sandbox_root)
        sandbox_root.mkdir(mode=0o700)
        worktree = sandbox_root / "worktree"
        worktree.mkdir(mode=0o700)
        for entry in bundle.files:
            source = self._artifacts.read_file(
                run.tenant_id, run.bundle_id, entry.path
            )
            target = worktree.joinpath(*entry.path.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source.content, encoding="utf-8")
            target.chmod(0o700 if entry.executable else 0o600)
        self._make_tree_writable(worktree)
        for name in ("tmp", "home", "runtime"):
            directory = sandbox_root / name
            directory.mkdir(mode=0o700)
        return sandbox_root, worktree

    def _command_for(self, profile_id: str) -> tuple[str, ...]:
        if profile_id == BUILD_PROFILE_ID:
            return (
                str(self._python_link),
                "-m",
                "compileall",
                "-q",
                "src",
                "tests",
            )
        if profile_id == TEST_PROFILE_ID:
            return (
                str(self._python_link),
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                "-q",
            )
        raise PolicyViolationError(f"sandbox profile is not allowlisted: {profile_id}")

    def _environment(self, sandbox_root: Path, worktree: Path) -> dict[str, str]:
        python_paths = [str(worktree / "src")]
        if self._bundled_vendor is not None:
            python_paths.append(str(self._bundled_vendor))
        return {
            "HOME": str(sandbox_root / "home"),
            "TMPDIR": str(sandbox_root / "tmp"),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "LANG": "C",
            "LC_ALL": "C",
            "PYTHONNOUSERSITE": "1",
            "PYTHONPATH": os.pathsep.join(python_paths),
            "PYTHONPYCACHEPREFIX": str(sandbox_root / "runtime" / "pycache"),
        }

    def _sandbox_profile(self, sandbox_root: Path) -> str:
        readable_roots = tuple(
            dict.fromkeys(
                root
                for root in (
                    self._runtime_root,
                    self._venv_root,
                    self._bundled_vendor,
                    sandbox_root,
                )
                if root is not None
            )
        )
        metadata_ancestors: set[Path] = set()
        for root in readable_roots:
            current = root
            while current != current.parent:
                metadata_ancestors.add(current)
                if current == Path("/Users"):
                    break
                current = current.parent
        return "\n".join(
            (
                "(version 1)",
                "(allow default)",
                "(deny network*)",
                "(deny process-exec)",
                (
                    "(allow process-exec "
                    + " ".join(
                        f"(literal {_sandbox_literal(path)})"
                        for path in self._python_exec_allowlist
                    )
                    + ")"
                ),
                (
                    "(deny file-read* (subpath \"/Users\") "
                    "(subpath \"/Volumes\") (subpath \"/Network\") "
                    "(subpath \"/private/var/root\") "
                    "(subpath \"/private/var/db/dslocal\"))"
                ),
                (
                    "(allow file-read-metadata "
                    + " ".join(
                        f"(literal {_sandbox_literal(path)})"
                        for path in sorted(metadata_ancestors, key=str)
                    )
                    + ")"
                ),
                "(allow file-read* "
                + " ".join(
                    f"(subpath {_sandbox_literal(root)})" for root in readable_roots
                )
                + ")",
                "(deny file-write*)",
                (
                    "(allow file-write* (literal \"/dev/null\") "
                    f"(subpath {_sandbox_literal(sandbox_root)}))"
                ),
            )
        )

    def _resource_limiter(
        self,
        run: SandboxRun,
        per_stream_limit: int,
        baseline_process_count: int,
    ):
        def limit() -> None:
            limits = (
                (getattr(resource, "RLIMIT_CORE", None), 0),
                (getattr(resource, "RLIMIT_FSIZE", None), per_stream_limit),
                (getattr(resource, "RLIMIT_NOFILE", None), 64),
                (
                    getattr(resource, "RLIMIT_NPROC", None),
                    baseline_process_count + run.max_processes,
                ),
                (getattr(resource, "RLIMIT_CPU", None), run.timeout_seconds + 1),
            )
            for resource_id, value in limits:
                if resource_id is None:
                    continue
                try:
                    resource.setrlimit(resource_id, (value, value))
                except (OSError, ValueError):
                    if resource_id in {
                        getattr(resource, "RLIMIT_NPROC", None),
                        getattr(resource, "RLIMIT_NOFILE", None),
                    }:
                        raise

        return limit

    @staticmethod
    def _process_count_for_current_user() -> int:
        if platform.system() != "Darwin":
            raise PolicyViolationError(
                "sandbox process baseline is supported only on macOS"
            )
        try:
            class ProcessInfo(ctypes.Structure):
                _fields_ = (
                    ("pid", ctypes.c_uint32),
                    ("ppid", ctypes.c_uint32),
                    ("pgid", ctypes.c_uint32),
                    ("status", ctypes.c_uint32),
                    ("command", ctypes.c_char * 16),
                    ("flags", ctypes.c_uint32),
                    ("uid", ctypes.c_uint32),
                    ("gid", ctypes.c_uint32),
                    ("ruid", ctypes.c_uint32),
                    ("rgid", ctypes.c_uint32),
                    ("svuid", ctypes.c_uint32),
                    ("svgid", ctypes.c_uint32),
                    ("reserved", ctypes.c_uint32),
                )

            library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
            library.proc_listallpids.argtypes = [ctypes.c_void_p, ctypes.c_int]
            library.proc_listallpids.restype = ctypes.c_int
            library.proc_pidinfo.argtypes = [
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_uint64,
                ctypes.c_void_p,
                ctypes.c_int,
            ]
            library.proc_pidinfo.restype = ctypes.c_int
            capacity = library.proc_listallpids(None, 0) + 64
            if capacity <= 64:
                raise OSError(ctypes.get_errno(), "proc_listallpids count failed")
            pids = (ctypes.c_int * capacity)()
            found = library.proc_listallpids(pids, ctypes.sizeof(pids))
            if found <= 0:
                raise OSError(ctypes.get_errno(), "proc_listallpids failed")
            current_uid = os.getuid()
            process_count = 0
            for pid in pids[:found]:
                info = ProcessInfo()
                size = library.proc_pidinfo(
                    pid,
                    13,  # PROC_PIDT_SHORTBSDINFO
                    0,
                    ctypes.byref(info),
                    ctypes.sizeof(info),
                )
                if size == ctypes.sizeof(info) and info.uid == current_uid:
                    process_count += 1
            if process_count < 1:
                raise OSError("libproc did not include the current process")
            return process_count
        except (OSError, ValueError) as error:
            raise PolicyViolationError(
                f"cannot establish sandbox process baseline: {error}"
            ) from error

    @staticmethod
    def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            return

    @staticmethod
    def _truncate_output(
        stdout: bytes, stderr: bytes, limit: int
    ) -> tuple[bytes, bytes]:
        stdout_limit = limit // 2
        stderr_limit = limit - stdout_limit
        return stdout[:stdout_limit], stderr[:stderr_limit]

    @staticmethod
    def _excerpt(value: bytes) -> str:
        text = value.decode("utf-8", errors="replace")
        if len(text) <= 8000:
            return text
        return text[:7970] + "\n...[truncated]"

    def _cleanup_run_directories(self, run: SandboxRun) -> None:
        tenant_root = (
            self._root
            / "projects"
            / _sha256(run.tenant_id.encode("utf-8"))[:24]
            / _sha256(run.project_id.encode("utf-8"))[:32]
        )
        if not tenant_root.exists():
            return
        for candidate in tenant_root.glob(f"{run.id}-attempt-*"):
            self._remove_tree(candidate)

    @staticmethod
    def _make_tree_writable(root: Path) -> None:
        for candidate in root.rglob("*"):
            if candidate.is_symlink():
                raise PersistenceError(
                    f"sandbox source copy contains a symlink: {candidate}"
                )
            candidate.chmod(0o700 if candidate.is_dir() else 0o600)
        root.chmod(0o700)

    @staticmethod
    def _remove_tree(root: Path) -> None:
        if root.is_symlink():
            raise PersistenceError(f"sandbox root cannot be a symlink: {root}")
        SandboxService._make_tree_writable(root)
        shutil.rmtree(root)
