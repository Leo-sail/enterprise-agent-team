from __future__ import annotations

from pathlib import Path

import yaml

from .domain import AgentTemplate, LifecycleDefinition, RoleDefinition
from .errors import PolicyViolationError
from .store import InMemoryStore


REQUIRED_PROMPT_SECTIONS = (
    "## Mission",
    "## Controlled inputs",
    "## Authority boundaries",
    "## Required process",
    "## Quality standards",
    "## Required outputs",
    "## Stop and escalation",
    "## Evidence and audit",
)


def _load_yaml(path: Path) -> dict:
    if not path.is_file():
        raise PolicyViolationError(f"required registry file does not exist: {path}")
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise PolicyViolationError(f"registry root must be a mapping: {path}")
    return value


def validate_enterprise_prompt(path: Path, expected_name: str) -> None:
    if not path.is_file():
        raise PolicyViolationError(f"agent prompt does not exist: {path}")
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise PolicyViolationError(f"agent prompt must start with YAML frontmatter: {path}")
    metadata = yaml.safe_load(parts[1])
    if not isinstance(metadata, dict) or metadata.get("name") != expected_name:
        raise PolicyViolationError(f"agent prompt name does not match template: {path}")
    if not metadata.get("description") or not metadata.get("tools"):
        raise PolicyViolationError(f"agent prompt requires description and least-privilege tools: {path}")
    missing = [section for section in REQUIRED_PROMPT_SECTIONS if section not in parts[2]]
    if missing:
        raise PolicyViolationError(
            f"agent prompt is missing enterprise sections {missing}: {path}"
        )


def validate_agent_skill(path: Path, expected_name: str) -> None:
    if not path.is_file():
        raise PolicyViolationError(f"agent Skill does not exist: {path}")
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise PolicyViolationError(f"agent Skill must start with YAML frontmatter: {path}")
    metadata = yaml.safe_load(parts[1])
    if not isinstance(metadata, dict) or metadata.get("name") != expected_name:
        raise PolicyViolationError(f"agent Skill name does not match its folder: {path}")
    if not isinstance(metadata.get("description"), str) or len(metadata["description"]) < 20:
        raise PolicyViolationError(f"agent Skill requires a precise description: {path}")


def load_registries(
    store: InMemoryStore,
    roles_path: Path,
    lifecycle_path: Path,
    agent_root: Path,
    agent_skills_root: Path,
) -> None:
    roles_document = _load_yaml(roles_path)
    roles = roles_document.get("roles")
    if not isinstance(roles, list) or not roles:
        raise PolicyViolationError("roles registry must contain a non-empty roles list")
    system_roles = roles_document.get("system_roles", [])
    if not isinstance(system_roles, list):
        raise PolicyViolationError("system_roles must be a list")
    if roles_document.get("responsibility_role_count") != 86 or len(roles) != 86:
        raise PolicyViolationError("regulated responsibility catalog must contain exactly 86 roles")
    for item in [*roles, *system_roles]:
        store.register_role(RoleDefinition.model_validate(item))

    lifecycle_document = _load_yaml(lifecycle_path)
    lifecycle = LifecycleDefinition.model_validate(
        {
            key: lifecycle_document[key]
            for key in (
                "id",
                "version",
                "source_sha256",
                "responsibility_role_count",
                "stages",
                "edges",
            )
        }
    )
    if lifecycle.responsibility_role_count != 86 or len(lifecycle.stages) != 15:
        raise PolicyViolationError("regulated lifecycle requires 86 roles and 15 stages")
    if lifecycle.source_sha256 != roles_document.get("source_sha256"):
        raise PolicyViolationError("role and lifecycle registries have different source hashes")
    stage_codes = {stage.code for stage in lifecycle.stages}
    if len(stage_codes) != len(lifecycle.stages):
        raise PolicyViolationError("lifecycle stage codes must be unique")
    for stage in lifecycle.stages:
        assigned_roles = {
            *stage.accountable_role_ids,
            *stage.responsible_role_ids,
            *stage.consulted_role_ids,
            *stage.informed_role_ids,
        }
        for role_id in assigned_roles:
            store.get_role(role_id)
        targets = set(lifecycle.edges.get(stage.code, ()))
        if targets != set((*stage.next_stage_codes, *stage.return_stage_codes)):
            raise PolicyViolationError(
                f"lifecycle edge registry differs from stage contract: {stage.code}"
            )
        if not targets.issubset(stage_codes):
            raise PolicyViolationError(f"lifecycle stage has unknown edge target: {stage.code}")
    store.register_lifecycle_definition(lifecycle)

    if not agent_skills_root.is_dir():
        raise PolicyViolationError(f"agent Skills root does not exist: {agent_skills_root}")
    for skill_path in sorted(agent_skills_root.glob("*/SKILL.md")):
        skill_id = skill_path.parent.name
        validate_agent_skill(skill_path, skill_id)
        store.register_agent_skill(skill_id)

    for config_path in sorted(agent_root.glob("*/agent.yaml")):
        config = _load_yaml(config_path)
        prompt_ref = config.get("prompt_ref")
        if not isinstance(prompt_ref, str):
            raise PolicyViolationError(f"agent prompt_ref is required: {config_path}")
        prompt_path = config_path.parent / prompt_ref
        validate_enterprise_prompt(prompt_path, config["id"])
        template = AgentTemplate.model_validate(
            {**config, "prompt_ref": str(prompt_path.relative_to(agent_root.parent))}
        )
        store.get_role(template.role_id)
        if template.reviewer_role_id:
            store.get_role(template.reviewer_role_id)
        missing_skills = sorted(
            set(template.skills) - set(store.list_agent_skill_ids())
        )
        if missing_skills:
            raise PolicyViolationError(
                f"agent template references missing Skills {missing_skills}: {config_path}"
            )
        store.register_template(template)

    if not store.list_templates():
        raise PolicyViolationError("at least one agent template is required")
    templates = {template.id: template for template in store.list_templates()}
    skills = set(store.list_agent_skill_ids())
    for role in store.list_roles():
        if role.catalog_kind != "responsibility":
            continue
        if role.agent_template_id is None or role.agent_template_id not in templates:
            raise PolicyViolationError(f"responsibility role lacks Agent Template: {role.id}")
        if templates[role.agent_template_id].role_id != role.id:
            raise PolicyViolationError(f"role Agent Template ownership mismatch: {role.id}")
        if set(role.skill_ids) - skills:
            raise PolicyViolationError(f"responsibility role lacks generated Skill: {role.id}")
        if not set(role.lifecycle_stage_codes).issubset(stage_codes):
            raise PolicyViolationError(f"responsibility role has unknown lifecycle stage: {role.id}")
