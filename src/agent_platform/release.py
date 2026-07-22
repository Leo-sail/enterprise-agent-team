from __future__ import annotations

import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .artifacts import ArtifactService
from .domain import (
    ArtifactKind,
    GraphRunStatus,
    ReleaseCreate,
    ReleaseDecision,
    ReleaseDecisionType,
    ReleaseDeploy,
    ReleaseEvent,
    ReleaseMonitor,
    ReleasePreflight,
    ReleaseRollback,
    ReleaseRun,
    ReleaseStatus,
    ReleaseTargetState,
    SandboxRunStatus,
    new_id,
    utc_now,
)
from .errors import ConflictError, InvalidTransitionError, NotFoundError, PolicyViolationError
from .settings import Settings
from .project_isolation import assert_same_project
from .store import InMemoryStore


LOCAL_TARGET_ID = "local-loopback-v1"


def _canonical_sha256(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ReleaseService:
    """Builds immutable releases and drives a fixed loopback blue-green target."""

    def __init__(
        self,
        settings: Settings,
        store: InMemoryStore,
        artifacts: ArtifactService,
    ) -> None:
        self._settings = settings
        self._store = store
        self._artifacts = artifacts
        root = settings.deployment_root_path
        if root is None:
            root = Path(tempfile.mkdtemp(prefix="agent-platform-deployments-"))
        self._root = root.expanduser().resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self._root.chmod(0o700)
        self._processes: dict[str, subprocess.Popen[bytes]] = {}

    def create(
        self,
        tenant_id: str,
        request: ReleaseCreate,
        actor_id: str,
    ) -> ReleaseRun:
        if request.target_id != LOCAL_TARGET_ID:
            raise PolicyViolationError(
                f"release target is not allowlisted: {request.target_id}"
            )
        graph = self._store.get_graph_run(tenant_id, request.graph_run_id)
        if graph.status != GraphRunStatus.COMPLETED:
            raise InvalidTransitionError(
                f"release requires a completed Graph: {graph.status}"
            )
        result = graph.state.work_result
        if not isinstance(result, dict):
            raise PolicyViolationError("completed Graph has no structured work result")
        bundle_id = result.get("source_bundle_id")
        build_run_id = result.get("build_run_id")
        test_run_id = result.get("test_run_id")
        if not all(isinstance(value, str) and value for value in (
            bundle_id,
            build_run_id,
            test_run_id,
        )):
            raise PolicyViolationError("Graph release evidence is incomplete")
        bundle = self._artifacts.get(tenant_id, bundle_id)
        assert_same_project(graph.project_id, bundle.project_id)
        if bundle.kind != ArtifactKind.SOURCE_BUNDLE:
            raise PolicyViolationError("release requires a source Bundle")
        if bundle.task_id != graph.task_id or bundle.run_id != graph.id:
            raise PolicyViolationError("release Bundle is not bound to the completed Graph")
        verification = self._artifacts.verify(tenant_id, bundle.id)
        if not verification.valid:
            raise PolicyViolationError(
                f"release Bundle verification failed: {verification.errors}"
            )
        build = self._store.get_sandbox_run(tenant_id, build_run_id)
        test = self._store.get_sandbox_run(tenant_id, test_run_id)
        assert_same_project(graph.project_id, build.project_id, test.project_id)
        self._require_passing_evidence(bundle.id, build, test)
        port_seed = _canonical_sha256(
            {
                "tenant_id": tenant_id,
                "project_id": graph.project_id,
                "graph_run_id": graph.id,
                "release_version": request.release_version,
                "target_id": request.target_id,
            }
        )
        port = request.requested_port or 9200 + int(port_seed[:8], 16) % 400
        release_id = f"release_{port_seed[:32]}"
        manifest = {
            "schema_version": "1.0.0",
            "tenant_id": tenant_id,
            "project_id": graph.project_id,
            "task_id": graph.task_id,
            "graph_run_id": graph.id,
            "bundle_id": bundle.id,
            "bundle_sha256": bundle.bundle_sha256,
            "build_run_id": build.id,
            "build_evidence_sha256": build.evidence_sha256,
            "test_run_id": test.id,
            "test_evidence_sha256": test.evidence_sha256,
            "release_version": request.release_version,
            "target_id": request.target_id,
            "port": port,
        }
        try:
            existing = self._store.get_release(tenant_id, release_id)
        except NotFoundError:
            existing = None
        if existing is not None:
            if existing.manifest_sha256 != _canonical_sha256(manifest):
                raise ConflictError("deterministic release ID resolved different evidence")
            return existing
        release = ReleaseRun(
            id=release_id,
            tenant_id=tenant_id,
            project_id=graph.project_id,
            task_id=graph.task_id,
            graph_run_id=graph.id,
            bundle_id=bundle.id,
            bundle_sha256=bundle.bundle_sha256,
            build_run_id=build.id,
            test_run_id=test.id,
            test_evidence_sha256=test.evidence_sha256 or "",
            release_version=request.release_version,
            target_id=request.target_id,
            port=port,
            manifest_sha256=_canonical_sha256(manifest),
        )
        saved, _ = self._store.add_release_with_event(
            release,
            event_type="release.created",
            actor_id=actor_id,
            payload=manifest,
        )
        return saved

    def get(self, tenant_id: str, release_id: str) -> ReleaseRun:
        return self._store.get_release(tenant_id, release_id)

    def list(self, tenant_id: str) -> tuple[ReleaseRun, ...]:
        return self._store.list_releases(tenant_id)

    def events(self, tenant_id: str, release_id: str) -> tuple[ReleaseEvent, ...]:
        return self._store.list_release_events(tenant_id, release_id)

    def targets(self, tenant_id: str) -> tuple[ReleaseTargetState, ...]:
        return self._store.list_release_targets(tenant_id)

    def preflight(
        self,
        tenant_id: str,
        release_id: str,
        request: ReleasePreflight,
        actor_id: str,
    ) -> ReleaseRun:
        current = self.get(tenant_id, release_id)
        self._require_version(current, request.expected_version)
        if current.status != ReleaseStatus.CREATED:
            raise InvalidTransitionError(
                f"release preflight cannot run from {current.status}"
            )
        checks = self._preflight_checks(current, require_available_port=True)
        now = utc_now()
        updated = current.model_copy(
            update={
                "status": ReleaseStatus.WAITING_APPROVAL,
                "preflight_checks": checks,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_release_with_event(
            updated,
            expected_version=current.version,
            event_type="release.preflight_passed",
            actor_id=actor_id,
            payload={"checks": checks, "manifest_sha256": current.manifest_sha256},
        )
        return saved

    def decide(
        self,
        tenant_id: str,
        release_id: str,
        request: ReleaseDecision,
        actor_id: str,
    ) -> ReleaseRun:
        current = self.get(tenant_id, release_id)
        self._require_version(current, request.expected_version)
        if current.status != ReleaseStatus.WAITING_APPROVAL:
            raise InvalidTransitionError(
                f"release decision cannot run from {current.status}"
            )
        now = utc_now()
        approved = request.decision == ReleaseDecisionType.APPROVE
        updated = current.model_copy(
            update={
                "status": ReleaseStatus.APPROVED if approved else ReleaseStatus.REJECTED,
                "approved_by": actor_id,
                "approval_reason": request.reason,
                "approval_evidence_refs": tuple(dict.fromkeys(request.evidence_refs)),
                "approved_at": now,
                "finished_at": None if approved else now,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_release_with_event(
            updated,
            expected_version=current.version,
            event_type=("release.approved" if approved else "release.rejected"),
            actor_id=actor_id,
            payload={
                "decision": request.decision.value,
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
            },
        )
        return saved

    def deploy(
        self,
        tenant_id: str,
        release_id: str,
        request: ReleaseDeploy,
        actor_id: str,
    ) -> ReleaseRun:
        current = self.get(tenant_id, release_id)
        self._require_version(current, request.expected_version)
        if current.status != ReleaseStatus.APPROVED:
            raise InvalidTransitionError(
                f"release deployment cannot run from {current.status}"
            )
        if not self._settings.deployment_execution_enabled:
            raise PolicyViolationError("release deployment execution is disabled")
        self._preflight_checks(current, require_available_port=True)
        materialized = self._artifacts.materialize(tenant_id, current.bundle_id)
        workspace = Path(materialized.workspace_path)
        command = self._command(workspace, current.port)
        process = self._start_process(current, workspace, command)
        try:
            health_checks = self._wait_until_healthy(
                current,
                process,
                checks=self._settings.deployment_canary_health_checks,
            )
        except Exception as error:
            self._terminate(current, process)
            failed = current.model_copy(
                update={
                    "status": ReleaseStatus.FAILED,
                    "rollback_reason": str(error)[:4000],
                    "finished_at": utc_now(),
                    "version": current.version + 1,
                    "updated_at": utc_now(),
                }
            )
            self._store.save_release_with_event(
                failed,
                expected_version=current.version,
                event_type="release.canary_failed",
                actor_id=actor_id,
                payload={"error": str(error)},
            )
            raise
        try:
            target = self._store.get_release_target(tenant_id, current.target_id)
            expected_target_version: int | None = target.version
            previous_release_id = target.active_release_id
            updated_target = target.model_copy(
                update={
                    "active_release_id": current.id,
                    "previous_release_id": previous_release_id,
                    "version": target.version + 1,
                    "updated_at": utc_now(),
                }
            )
        except NotFoundError:
            expected_target_version = None
            previous_release_id = None
            target_id = _canonical_sha256(
                {
                    "tenant_id": tenant_id,
                    "project_id": current.project_id,
                    "target_id": current.target_id,
                }
            )[:32]
            updated_target = ReleaseTargetState(
                id=f"releasetarget_{target_id}",
                tenant_id=tenant_id,
                project_id=current.project_id,
                target_id=current.target_id,
                active_release_id=current.id,
            )
        now = utc_now()
        running = current.model_copy(
            update={
                "status": ReleaseStatus.RUNNING,
                "pid": process.pid,
                "process_command_sha256": _canonical_sha256(command),
                "health_url": self._health_url(current.port),
                "health_checks_passed": health_checks,
                "previous_release_id": previous_release_id,
                "deployed_at": now,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        try:
            saved, _, _ = self._store.activate_release(
                running,
                updated_target,
                expected_release_version=current.version,
                expected_target_version=expected_target_version,
                event_type="release.canary_promoted",
                actor_id=actor_id,
                payload={
                    "pid": process.pid,
                    "health_url": running.health_url,
                    "health_checks_passed": health_checks,
                    "previous_release_id": previous_release_id,
                },
            )
        except Exception:
            self._terminate(current, process)
            raise
        self._processes[current.id] = process
        return saved

    def monitor(
        self,
        tenant_id: str,
        release_id: str,
        request: ReleaseMonitor,
        actor_id: str,
    ) -> ReleaseRun:
        current = self.get(tenant_id, release_id)
        self._require_version(current, request.expected_version)
        if current.status != ReleaseStatus.RUNNING:
            raise InvalidTransitionError(
                f"release monitor cannot run from {current.status}"
            )
        target = self._store.get_release_target(tenant_id, current.target_id)
        if target.active_release_id != current.id:
            raise InvalidTransitionError("release is running as standby, not active")
        if self._process_alive(current) and self._health_check(current):
            updated = current.model_copy(
                update={
                    "health_checks_passed": current.health_checks_passed + 1,
                    "version": current.version + 1,
                    "updated_at": utc_now(),
                }
            )
            saved, _ = self._store.save_release_with_event(
                updated,
                expected_version=current.version,
                event_type="release.health_healthy",
                actor_id=actor_id,
                payload={"health_url": current.health_url},
            )
            return saved
        return self._rollback(
            current,
            target,
            reason="Automatic rollback after failed process or health check",
            evidence_refs=(f"release-health://{current.id}/failed",),
            actor_id=actor_id,
        )

    def rollback(
        self,
        tenant_id: str,
        release_id: str,
        request: ReleaseRollback,
        actor_id: str,
    ) -> ReleaseRun:
        current = self.get(tenant_id, release_id)
        self._require_version(current, request.expected_version)
        if current.status != ReleaseStatus.RUNNING:
            raise InvalidTransitionError(
                f"release rollback cannot run from {current.status}"
            )
        target = self._store.get_release_target(tenant_id, current.target_id)
        if target.active_release_id != current.id:
            raise InvalidTransitionError("only the active release can be rolled back")
        return self._rollback(
            current,
            target,
            reason=request.reason,
            evidence_refs=request.evidence_refs,
            actor_id=actor_id,
        )

    def _rollback(
        self,
        current: ReleaseRun,
        target: ReleaseTargetState,
        *,
        reason: str,
        evidence_refs: tuple[str, ...],
        actor_id: str,
    ) -> ReleaseRun:
        previous_id = target.previous_release_id
        restored_id: str | None = None
        if previous_id is not None:
            previous = self.get(current.tenant_id, previous_id)
            if previous.status == ReleaseStatus.RUNNING and self._process_alive(previous):
                if self._health_check(previous):
                    restored_id = previous.id
        self._terminate(current, self._processes.get(current.id))
        now = utc_now()
        rolled_back = current.model_copy(
            update={
                "status": ReleaseStatus.ROLLED_BACK,
                "rollback_reason": reason,
                "finished_at": now,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        updated_target = target.model_copy(
            update={
                "active_release_id": restored_id,
                "previous_release_id": None,
                "version": target.version + 1,
                "updated_at": now,
            }
        )
        saved, _, _ = self._store.activate_release(
            rolled_back,
            updated_target,
            expected_release_version=current.version,
            expected_target_version=target.version,
            event_type="release.rolled_back",
            actor_id=actor_id,
            payload={
                "reason": reason,
                "evidence_refs": evidence_refs,
                "restored_release_id": restored_id,
            },
        )
        return saved

    def _preflight_checks(
        self, release: ReleaseRun, *, require_available_port: bool
    ) -> tuple[str, ...]:
        verification = self._artifacts.verify(release.tenant_id, release.bundle_id)
        if not verification.valid or verification.bundle_sha256 != release.bundle_sha256:
            raise PolicyViolationError("release Bundle changed or failed verification")
        bundle = self._artifacts.get(release.tenant_id, release.bundle_id)
        paths = {item.path for item in bundle.files}
        required = {"pyproject.toml", "src/app/main.py", "tests/test_app.py"}
        missing = sorted(required - paths)
        if missing:
            raise PolicyViolationError(f"release Bundle lacks required files: {missing}")
        build = self._store.get_sandbox_run(release.tenant_id, release.build_run_id)
        test = self._store.get_sandbox_run(release.tenant_id, release.test_run_id)
        self._require_passing_evidence(release.bundle_id, build, test)
        if test.evidence_sha256 != release.test_evidence_sha256:
            raise PolicyViolationError("release TestRun evidence hash changed")
        if require_available_port and not self._port_available(release.port):
            raise PolicyViolationError(f"release port is not available: {release.port}")
        return (
            "bundle_sha256_verified",
            "required_entrypoint_present",
            "build_run_passed",
            "test_run_passed_and_cleaned",
            "loopback_target_allowlisted",
            "port_available",
        )

    @staticmethod
    def _require_passing_evidence(bundle_id: str, build: Any, test: Any) -> None:
        if build.bundle_id != bundle_id or test.bundle_id != bundle_id:
            raise PolicyViolationError("Build/Test evidence belongs to another Bundle")
        if build.status != SandboxRunStatus.PASSED or not build.cleanup_completed:
            raise PolicyViolationError("release requires a passing cleaned BuildRun")
        if (
            test.status != SandboxRunStatus.PASSED
            or not test.cleanup_completed
            or test.evidence_sha256 is None
        ):
            raise PolicyViolationError("release requires a passing cleaned TestRun")

    def _start_process(
        self,
        release: ReleaseRun,
        workspace: Path,
        command: tuple[str, ...],
    ) -> subprocess.Popen[bytes]:
        release_root = (
            self._root
            / "projects"
            / _canonical_sha256(release.tenant_id)[:24]
            / _canonical_sha256(release.project_id)[:32]
            / release.id
        )
        release_root.mkdir(parents=True, exist_ok=True)
        release_root.chmod(0o700)
        runtime_root = release_root / "runtime"
        runtime_root.mkdir(exist_ok=True)
        runtime_root.chmod(0o700)
        log_path = release_root / "application.log"
        environment = {
            "HOME": str(runtime_root),
            "TMPDIR": str(runtime_root),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "LANG": "C",
            "LC_ALL": "C",
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "AGENT_RELEASE_ID": release.id,
        }
        with log_path.open("ab", buffering=0) as output:
            return subprocess.Popen(
                command,
                cwd=workspace,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )

    @staticmethod
    def _command(workspace: Path, port: int) -> tuple[str, ...]:
        return (
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            str(workspace / "src"),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
            "--log-level",
            "warning",
        )

    def _wait_until_healthy(
        self,
        release: ReleaseRun,
        process: subprocess.Popen[bytes],
        *,
        checks: int,
    ) -> int:
        passed = 0
        deadline = time.monotonic() + self._settings.deployment_start_timeout_seconds
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise PolicyViolationError(
                    f"release process exited during canary startup: {process.returncode}"
                )
            if self._health_check(release):
                passed += 1
                if passed >= checks:
                    return passed
            else:
                passed = 0
            time.sleep(0.1)
        raise PolicyViolationError("release canary health checks timed out")

    @staticmethod
    def _health_url(port: int) -> str:
        return f"http://127.0.0.1:{port}/health"

    def _health_check(self, release: ReleaseRun) -> bool:
        try:
            with urllib.request.urlopen(
                self._health_url(release.port),
                timeout=self._settings.deployment_health_timeout_seconds,
            ) as response:
                if response.status != 200:
                    return False
                payload = json.loads(response.read().decode("utf-8"))
                return isinstance(payload, dict) and payload.get("status") == "ok"
        except (OSError, ValueError, urllib.error.URLError):
            return False

    @staticmethod
    def _port_available(port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                return False
        return True

    def _process_alive(self, release: ReleaseRun) -> bool:
        process = self._processes.get(release.id)
        if process is not None:
            return process.poll() is None
        if release.pid is None:
            return False
        try:
            os.kill(release.pid, 0)
        except OSError:
            return False
        result = subprocess.run(
            ["/bin/ps", "-p", str(release.pid), "-o", "command="],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        command = result.stdout
        return (
            result.returncode == 0
            and "uvicorn app.main:app" in command
            and f"--port {release.port}" in command
        )

    def _terminate(
        self,
        release: ReleaseRun,
        process: subprocess.Popen[bytes] | None,
    ) -> None:
        pid = process.pid if process is not None else release.pid
        if pid is None:
            return
        if process is None and not self._process_alive(release):
            return
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            self._processes.pop(release.id, None)
            return
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if process is not None and process.poll() is not None:
                self._processes.pop(release.id, None)
                return
            try:
                os.kill(pid, 0)
            except OSError:
                self._processes.pop(release.id, None)
                return
            time.sleep(0.05)
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self._processes.pop(release.id, None)

    @staticmethod
    def _require_version(release: ReleaseRun, expected_version: int) -> None:
        if release.version != expected_version:
            raise ConflictError(
                "release version changed: "
                f"expected {expected_version}, actual {release.version}"
            )
