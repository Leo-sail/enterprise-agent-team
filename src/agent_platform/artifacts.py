from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Protocol

from .domain import (
    ArtifactBundle,
    ArtifactBundleCreate,
    ArtifactFileContent,
    ArtifactFileEntry,
    ArtifactMaterialization,
    ArtifactVerification,
)
from .errors import ConflictError, NotFoundError, PersistenceError, PolicyViolationError
from .security import assert_no_sensitive_data
from .project_isolation import assert_same_project
from .store import InMemoryStore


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


class ArtifactBlobStore(Protocol):
    @property
    def durability_mode(self) -> str: ...

    def put(self, namespace: str, content: bytes) -> str: ...

    def get(self, namespace: str, sha256: str) -> bytes: ...


class InMemoryArtifactBlobStore:
    def __init__(self) -> None:
        self._blobs: dict[tuple[str, str], bytes] = {}

    @property
    def durability_mode(self) -> str:
        return "memory"

    def put(self, namespace: str, content: bytes) -> str:
        digest = _sha256(content)
        self._blobs.setdefault((namespace, digest), bytes(content))
        return digest

    def get(self, namespace: str, sha256: str) -> bytes:
        content = self._blobs.get((namespace, sha256))
        if content is None:
            raise PersistenceError(f"artifact blob is missing: {sha256}")
        if _sha256(content) != sha256:
            raise PersistenceError(f"artifact blob hash mismatch: {sha256}")
        return bytes(content)


class FilesystemArtifactBlobStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.root.chmod(0o700)

    @property
    def durability_mode(self) -> str:
        return "filesystem-cas"

    def put(self, namespace: str, content: bytes) -> str:
        digest = _sha256(content)
        target = self._path(namespace, digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.parent.is_symlink():
            raise PersistenceError(f"artifact CAS directory cannot be a symlink: {digest}")
        target.parent.chmod(0o700)
        if target.exists():
            if target.is_symlink() or not target.is_file():
                raise PersistenceError(f"artifact CAS entry is invalid: {digest}")
            existing = target.read_bytes()
            if _sha256(existing) != digest:
                raise PersistenceError(f"artifact CAS collision or corruption: {digest}")
            return digest
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{digest}.",
            dir=target.parent,
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.chmod(0o600)
            try:
                os.link(temporary, target)
            except FileExistsError:
                pass
            if not target.exists() or _sha256(target.read_bytes()) != digest:
                raise PersistenceError(f"artifact blob atomic write failed: {digest}")
            target.chmod(0o600)
        finally:
            temporary.unlink(missing_ok=True)
        return digest

    def get(self, namespace: str, sha256: str) -> bytes:
        target = self._path(namespace, sha256)
        if target.parent.is_symlink() or target.is_symlink():
            raise PersistenceError(f"artifact CAS path cannot use symlinks: {sha256}")
        try:
            content = target.read_bytes()
        except FileNotFoundError as error:
            legacy = self.root / sha256[:2] / sha256
            if not legacy.is_file() or legacy.is_symlink():
                raise PersistenceError(f"artifact blob is missing: {sha256}") from error
            content = legacy.read_bytes()
            if _sha256(content) != sha256:
                raise PersistenceError(f"legacy artifact blob hash mismatch: {sha256}")
            self.put(namespace, content)
            content = target.read_bytes()
        if _sha256(content) != sha256:
            raise PersistenceError(f"artifact blob hash mismatch: {sha256}")
        return content

    def _path(self, namespace: str, sha256: str) -> Path:
        if len(namespace) != 64 or any(character not in "0123456789abcdef" for character in namespace):
            raise PersistenceError("artifact project namespace is invalid")
        if len(sha256) != 64 or any(character not in "0123456789abcdef" for character in sha256):
            raise PersistenceError("artifact blob identifier is invalid")
        return self.root / namespace / sha256[:2] / sha256


class ArtifactService:
    _MAX_FILES = 100
    _BLOCKED_PARTS = {".git", ".hg", ".svn", "node_modules", "__pycache__"}
    _BLOCKED_NAMES = {".env", "id_rsa", "id_ed25519"}

    def __init__(
        self,
        store: InMemoryStore,
        blobs: ArtifactBlobStore,
        *,
        workspace_root: Path | None,
        max_file_bytes: int,
        max_bundle_bytes: int,
    ) -> None:
        self._store = store
        self._blobs = blobs
        self._workspace_root = workspace_root.resolve() if workspace_root else None
        self._max_file_bytes = max_file_bytes
        self._max_bundle_bytes = max_bundle_bytes
        if self._workspace_root is not None:
            self._workspace_root.mkdir(parents=True, exist_ok=True)
            self._workspace_root.chmod(0o700)

    @property
    def durability_mode(self) -> str:
        return self._blobs.durability_mode

    def create(
        self,
        tenant_id: str,
        request: ArtifactBundleCreate,
        actor_id: str,
    ) -> ArtifactBundle:
        task = self._store.get_task(tenant_id, request.task_id)
        namespace = self._namespace(tenant_id, task.project_id)
        assert_no_sensitive_data(request.description)
        if request.run_id is not None:
            self._validate_run(tenant_id, request.run_id, task.id)
        if len(request.files) > self._MAX_FILES:
            raise PolicyViolationError("artifact bundle exceeds the file count limit")
        entries: list[ArtifactFileEntry] = []
        seen_paths: set[str] = set()
        total_bytes = 0
        for source in request.files:
            path = self._normalize_path(source.path)
            collision_key = path.casefold()
            if collision_key in seen_paths:
                raise PolicyViolationError(
                    f"artifact path collides case-insensitively: {path}"
                )
            seen_paths.add(collision_key)
            assert_no_sensitive_data(source.content)
            content = source.content.encode("utf-8")
            if len(content) > self._max_file_bytes:
                raise PolicyViolationError(f"artifact file exceeds size limit: {path}")
            total_bytes += len(content)
            if total_bytes > self._max_bundle_bytes:
                raise PolicyViolationError("artifact bundle exceeds total size limit")
            digest = self._blobs.put(namespace, content)
            entries.append(
                ArtifactFileEntry(
                    path=path,
                    media_type=source.media_type.strip(),
                    executable=source.executable,
                    size_bytes=len(content),
                    blob_sha256=digest,
                )
            )
        ordered = tuple(sorted(entries, key=lambda item: item.path))
        manifest = self._manifest(
            tenant_id=tenant_id,
            project_id=task.project_id,
            task_id=task.id,
            run_id=request.run_id,
            kind=request.kind.value,
            schema_version="2.0.0",
            revision=request.revision,
            description=request.description.strip(),
            files=ordered,
            created_by=actor_id,
        )
        bundle_sha256 = _canonical_sha256(manifest)
        bundle_id = f"bundle_{bundle_sha256[:40]}"
        try:
            return self._store.get_artifact_bundle(tenant_id, bundle_id)
        except NotFoundError:
            pass
        bundle = ArtifactBundle(
            id=bundle_id,
            artifact_ref=f"artifact-bundle://{bundle_id}@sha256:{bundle_sha256}",
            tenant_id=tenant_id,
            project_id=task.project_id,
            task_id=task.id,
            run_id=request.run_id,
            kind=request.kind,
            manifest_schema_version="2.0.0",
            revision=request.revision,
            description=request.description.strip(),
            files=ordered,
            file_count=len(ordered),
            total_bytes=total_bytes,
            bundle_sha256=bundle_sha256,
            created_by=actor_id,
        )
        try:
            return self._store.add_artifact_bundle(bundle)
        except (ConflictError, PersistenceError) as error:
            self._store.refresh()
            try:
                existing = self._store.get_artifact_bundle(tenant_id, bundle_id)
            except NotFoundError:
                raise error
            if existing.bundle_sha256 != bundle_sha256:
                raise
            return existing

    def get(self, tenant_id: str, bundle_id: str) -> ArtifactBundle:
        return self._store.get_artifact_bundle(tenant_id, bundle_id)

    def list(
        self,
        tenant_id: str,
        *,
        task_id: str | None = None,
    ) -> tuple[ArtifactBundle, ...]:
        return self._store.list_artifact_bundles(tenant_id, task_id=task_id)

    def read_file(
        self,
        tenant_id: str,
        bundle_id: str,
        path: str,
    ) -> ArtifactFileContent:
        bundle = self.get(tenant_id, bundle_id)
        normalized = self._normalize_path(path)
        entry = next((item for item in bundle.files if item.path == normalized), None)
        if entry is None:
            raise NotFoundError(f"artifact file not found: {bundle_id}/{normalized}")
        content = self._blobs.get(
            self._namespace(bundle.tenant_id, bundle.project_id),
            entry.blob_sha256,
        )
        if len(content) != entry.size_bytes:
            raise PersistenceError(f"artifact file size mismatch: {normalized}")
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise PersistenceError(f"artifact file is not valid UTF-8: {normalized}") from error
        return ArtifactFileContent(
            bundle_id=bundle.id,
            path=entry.path,
            media_type=entry.media_type,
            executable=entry.executable,
            content=text,
            size_bytes=entry.size_bytes,
            blob_sha256=entry.blob_sha256,
        )

    def verify(self, tenant_id: str, bundle_id: str) -> ArtifactVerification:
        bundle = self.get(tenant_id, bundle_id)
        errors: list[str] = []
        verified_files = 0
        for entry in bundle.files:
            try:
                content = self._blobs.get(
                    self._namespace(bundle.tenant_id, bundle.project_id),
                    entry.blob_sha256,
                )
                if len(content) != entry.size_bytes:
                    errors.append(f"size mismatch: {entry.path}")
                    continue
                verified_files += 1
            except PersistenceError as error:
                errors.append(str(error))
        manifest = self._manifest(
            tenant_id=bundle.tenant_id,
            project_id=bundle.project_id,
            task_id=bundle.task_id,
            run_id=bundle.run_id,
            kind=bundle.kind.value,
            schema_version=bundle.manifest_schema_version,
            revision=bundle.revision,
            description=bundle.description,
            files=bundle.files,
            created_by=bundle.created_by,
        )
        if _canonical_sha256(manifest) != bundle.bundle_sha256:
            errors.append("bundle manifest hash mismatch")
        return ArtifactVerification(
            bundle_id=bundle.id,
            artifact_ref=bundle.artifact_ref,
            valid=not errors,
            bundle_sha256=bundle.bundle_sha256,
            verified_files=verified_files,
            total_bytes=bundle.total_bytes,
            errors=tuple(errors),
        )

    def materialize(
        self,
        tenant_id: str,
        bundle_id: str,
    ) -> ArtifactMaterialization:
        if self._workspace_root is None:
            raise PolicyViolationError("managed workspace materialization is not configured")
        verification = self.verify(tenant_id, bundle_id)
        if not verification.valid:
            raise PersistenceError(
                f"artifact bundle failed verification: {verification.errors}"
            )
        bundle = self.get(tenant_id, bundle_id)
        project_directory = (
            self._workspace_root
            / "projects"
            / _sha256(tenant_id.encode("utf-8"))[:24]
            / _sha256(bundle.project_id.encode("utf-8"))[:32]
            / "artifacts"
        )
        project_directory.mkdir(parents=True, exist_ok=True)
        project_directory.chmod(0o700)
        target = project_directory / bundle.id
        if target.exists():
            self._verify_materialized(target, bundle)
            return self._materialization(bundle, target)
        temporary = Path(tempfile.mkdtemp(prefix=f".{bundle.id}.", dir=project_directory))
        try:
            for entry in bundle.files:
                output = temporary.joinpath(*PurePosixPath(entry.path).parts)
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(
                    self._blobs.get(
                        self._namespace(bundle.tenant_id, bundle.project_id),
                        entry.blob_sha256,
                    )
                )
                output.chmod(0o500 if entry.executable else 0o400)
            manifest_path = temporary / ".agent-platform-manifest.json"
            manifest_path.write_text(
                json.dumps(bundle.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            manifest_path.chmod(0o400)
            for directory in sorted(
                (item for item in temporary.rglob("*") if item.is_dir()),
                key=lambda item: len(item.parts),
                reverse=True,
            ):
                directory.chmod(0o500)
            try:
                temporary.rename(target)
                target.chmod(0o500)
            except FileExistsError:
                self._verify_materialized(target, bundle)
        finally:
            if temporary.exists():
                self._make_tree_writable(temporary)
                shutil.rmtree(temporary)
        self._verify_materialized(target, bundle)
        return self._materialization(bundle, target)

    def _validate_run(self, tenant_id: str, run_id: str, task_id: str) -> None:
        try:
            run = self._store.get_harness_run(tenant_id, run_id)
            run_task_id = run.task_id
        except NotFoundError:
            run = self._store.get_graph_run(tenant_id, run_id)
            run_task_id = run.task_id
        if run_task_id != task_id:
            raise PolicyViolationError("artifact run does not belong to the requested task")
        assert_same_project(self._store.get_task(tenant_id, task_id).project_id, run.project_id)

    @classmethod
    def _normalize_path(cls, value: str) -> str:
        normalized = unicodedata.normalize("NFC", value.strip())
        if not normalized or "\\" in normalized or "\x00" in normalized:
            raise PolicyViolationError("artifact path is invalid")
        path = PurePosixPath(normalized)
        if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
            raise PolicyViolationError(f"artifact path escapes the bundle: {value}")
        if path.as_posix() != normalized:
            raise PolicyViolationError(f"artifact path is not canonical: {value}")
        if any(part in cls._BLOCKED_PARTS for part in path.parts):
            raise PolicyViolationError(f"artifact path uses a blocked directory: {normalized}")
        name = path.name.casefold()
        if name in cls._BLOCKED_NAMES or name.endswith((".pem", ".key")):
            raise PolicyViolationError(f"artifact path may contain credentials: {normalized}")
        return normalized

    @staticmethod
    def _manifest(
        *,
        tenant_id: str,
        project_id: str,
        task_id: str,
        run_id: str | None,
        kind: str,
        schema_version: str,
        revision: int,
        description: str,
        files: tuple[ArtifactFileEntry, ...],
        created_by: str,
    ) -> dict[str, object]:
        return {
            "schema_version": schema_version,
            "tenant_id": tenant_id,
            **({"project_id": project_id} if schema_version == "2.0.0" else {}),
            "task_id": task_id,
            "run_id": run_id,
            "kind": kind,
            "revision": revision,
            "description": description,
            "created_by": created_by,
            "files": [item.model_dump(mode="json") for item in files],
        }

    @staticmethod
    def _namespace(tenant_id: str, project_id: str) -> str:
        return _sha256(f"{tenant_id}\0{project_id}".encode("utf-8"))

    def _verify_materialized(self, root: Path, bundle: ArtifactBundle) -> None:
        if not root.is_dir() or root.is_symlink():
            raise PersistenceError(f"managed workspace is invalid: {root}")
        expected_paths = {entry.path for entry in bundle.files}
        expected_paths.add(".agent-platform-manifest.json")
        actual_paths: set[str] = set()
        for candidate in root.rglob("*"):
            if candidate.is_symlink():
                raise PersistenceError(f"managed workspace contains a symlink: {candidate}")
            if candidate.is_file():
                actual_paths.add(candidate.relative_to(root).as_posix())
        if actual_paths != expected_paths:
            raise PersistenceError("managed workspace contains missing or unexpected files")
        for entry in bundle.files:
            target = root.joinpath(*PurePosixPath(entry.path).parts)
            if not target.is_file() or target.is_symlink():
                raise PersistenceError(f"materialized artifact file is missing: {entry.path}")
            if _sha256(target.read_bytes()) != entry.blob_sha256:
                raise PersistenceError(f"materialized artifact hash mismatch: {entry.path}")

    @staticmethod
    def _materialization(
        bundle: ArtifactBundle,
        target: Path,
    ) -> ArtifactMaterialization:
        return ArtifactMaterialization(
            bundle_id=bundle.id,
            artifact_ref=bundle.artifact_ref,
            workspace_path=str(target.resolve()),
            file_count=bundle.file_count,
            bundle_sha256=bundle.bundle_sha256,
        )

    @staticmethod
    def _make_tree_writable(root: Path) -> None:
        for candidate in root.rglob("*"):
            if candidate.is_dir():
                candidate.chmod(0o700)
            elif candidate.is_file():
                candidate.chmod(0o600)
        root.chmod(0o700)
