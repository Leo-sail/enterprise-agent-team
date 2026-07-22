from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import yaml

from .domain import ProjectCreate, ProjectDefinition, utc_now
from .errors import NotFoundError, PersistenceError, PolicyViolationError
from .project_isolation import assert_project_access, isolated_directory


PROJECT_RULES_VERSION = "1.1.0"


class ProjectService:
    def __init__(self, workspace_root: Path | None) -> None:
        self._root = workspace_root.resolve() if workspace_root is not None else None
        self._memory: dict[tuple[str, str], ProjectDefinition] = {}
        if self._root is not None:
            self._root.mkdir(parents=True, exist_ok=True)
            self._root.chmod(0o700)

    def ensure(
        self,
        tenant_id: str,
        request: ProjectCreate,
        actor_id: str,
    ) -> ProjectDefinition:
        project_id = assert_project_access(request.project_id)
        existing = self.find(tenant_id, project_id)
        if existing is not None:
            return existing
        if self._root is None:
            project = ProjectDefinition(
                id=project_id,
                tenant_id=tenant_id,
                display_name=request.display_name.strip(),
                workspace_path=f"memory://projects/{project_id}",
                rules_path=f"memory://projects/{project_id}/.enterprise-agent/project-rules.yaml",
                created_by=actor_id,
            )
            self._memory[(tenant_id, project_id)] = project
            return project

        project_root = isolated_directory(self._root, tenant_id, project_id)
        if project_root.exists() and (project_root.is_symlink() or not project_root.is_dir()):
            raise PersistenceError("managed project workspace is not a private directory")
        project_root.mkdir(parents=True, exist_ok=True)
        project_root.chmod(0o700)
        for name in ("workspace", "artifacts", "sandboxes", "checkpoints", "logs"):
            directory = project_root / name
            directory.mkdir(exist_ok=True)
            directory.chmod(0o700)
        control = project_root / "workspace" / ".enterprise-agent"
        control.mkdir(exist_ok=True)
        control.chmod(0o700)
        rules_path = control / "project-rules.yaml"
        project = ProjectDefinition(
            id=project_id,
            tenant_id=tenant_id,
            display_name=request.display_name.strip(),
            workspace_path=str((project_root / "workspace").resolve()),
            rules_path=str(rules_path.resolve()),
            created_by=actor_id,
            created_at=utc_now(),
        )
        self._atomic_yaml(rules_path, self._default_rules(project))
        self._atomic_json(project_root / "project.json", project.model_dump(mode="json"))
        return project

    def get(self, tenant_id: str, project_id: str) -> ProjectDefinition:
        project = self.find(tenant_id, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    def find(self, tenant_id: str, project_id: str) -> ProjectDefinition | None:
        normalized = assert_project_access(project_id)
        if self._root is None:
            return self._memory.get((tenant_id, normalized))
        root = isolated_directory(self._root, tenant_id, normalized)
        metadata = root / "project.json"
        if not metadata.is_file() or metadata.is_symlink():
            return None
        try:
            project = ProjectDefinition.model_validate_json(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise PersistenceError("managed project metadata is invalid") from error
        if project.tenant_id != tenant_id or project.id != normalized:
            raise PolicyViolationError("managed project metadata boundary mismatch")
        return project

    def rules(self, tenant_id: str, project_id: str) -> tuple[dict[str, object], str]:
        project = self.find(tenant_id, project_id)
        if project is None:
            project = self.ensure(
                tenant_id,
                ProjectCreate(
                    project_id=project_id,
                    display_name=f"Migrated {project_id}",
                ),
                "migration",
            )
        if self._root is None:
            rules = self._default_rules(project)
            encoded = yaml.safe_dump(rules, sort_keys=True).encode("utf-8")
            import hashlib

            return rules, hashlib.sha256(encoded).hexdigest()
        path = Path(project.rules_path)
        if not path.is_file() or path.is_symlink():
            raise PersistenceError("project rules file is missing or unsafe")
        try:
            raw = path.read_bytes()
            value = yaml.safe_load(raw)
        except (OSError, yaml.YAMLError) as error:
            raise PersistenceError("project rules file is invalid") from error
        if not isinstance(value, dict):
            raise PersistenceError("project rules must be a YAML mapping")
        if value.get("project_id") != project.id or value.get("tenant_id") != tenant_id:
            raise PolicyViolationError("project rules belong to another project")
        import hashlib

        return value, hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _default_rules(project: ProjectDefinition) -> dict[str, object]:
        return {
            "schema_version": PROJECT_RULES_VERSION,
            "project_id": project.id,
            "tenant_id": project.tenant_id,
            "isolation": {
                "cross_project_reads": False,
                "cross_project_writes": False,
                "cross_project_handoffs": False,
                "cross_project_artifact_reuse": False,
                "cross_project_memory_retrieval": False,
            },
            "context": {
                "project_files_are_authoritative_for_project_work": True,
                "long_term_memory_is_untrusted_non_project_data": True,
                "project_requirements_architecture_code_and_defects_stay_local": True,
            },
            "delivery": {
                "evidence_required": True,
                "independent_review_required": True,
                "production_approval_required": True,
                "comprehensive_acceptance_dossier_required": True,
                "final_distribution_bundle_required": True,
                "operational_handover_required": True,
                "final_owner_acceptance_required": True,
                "graph_or_deployment_alone_is_not_final_completion": True,
            },
        }

    @staticmethod
    def _atomic_yaml(path: Path, value: dict[str, object]) -> None:
        ProjectService._atomic_bytes(
            path,
            yaml.safe_dump(value, allow_unicode=False, sort_keys=True).encode("utf-8"),
        )

    @staticmethod
    def _atomic_json(path: Path, value: dict[str, object]) -> None:
        ProjectService._atomic_bytes(
            path,
            json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2).encode("utf-8"),
        )

    @staticmethod
    def _atomic_bytes(path: Path, content: bytes) -> None:
        descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.chmod(0o600)
            os.replace(temporary, path)
            path.chmod(0o600)
        finally:
            temporary.unlink(missing_ok=True)
