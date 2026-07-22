from __future__ import annotations

import hashlib
import re
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Iterator

from .errors import PolicyViolationError


PROJECT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,159}$")
_ACTIVE_PROJECT_ID: ContextVar[str | None] = ContextVar(
    "agent_platform_active_project_id",
    default=None,
)


def validate_project_id(project_id: str) -> str:
    normalized = project_id.strip()
    if not PROJECT_ID_PATTERN.fullmatch(normalized):
        raise PolicyViolationError(
            "project_id must be 3-160 safe ASCII characters: letters, digits, dot, underscore or hyphen"
        )
    return normalized


@contextmanager
def bind_project(project_id: str) -> Iterator[str]:
    normalized = validate_project_id(project_id)
    token = _ACTIVE_PROJECT_ID.set(normalized)
    try:
        yield normalized
    finally:
        _ACTIVE_PROJECT_ID.reset(token)


def active_project_id() -> str | None:
    return _ACTIVE_PROJECT_ID.get()


def require_active_project() -> str:
    project_id = active_project_id()
    if project_id is None:
        raise PolicyViolationError("a bound project context is required for this operation")
    return project_id


def assert_project_access(project_id: str) -> str:
    normalized = validate_project_id(project_id)
    active = active_project_id()
    if active is not None and active != normalized:
        raise PolicyViolationError("cross-project access is forbidden")
    return normalized


def assert_same_project(*project_ids: str) -> str:
    normalized = tuple(validate_project_id(item) for item in project_ids)
    if not normalized or len(set(normalized)) != 1:
        raise PolicyViolationError("cross-project aggregate binding is forbidden")
    return assert_project_access(normalized[0])


def isolated_directory(root: Path, tenant_id: str, project_id: str) -> Path:
    normalized = assert_project_access(project_id)
    tenant_key = hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()[:24]
    project_key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:32]
    base = root.resolve()
    candidate = (base / "projects" / tenant_key / project_key).resolve()
    if not candidate.is_relative_to(base):
        raise PolicyViolationError("project workspace escaped the managed root")
    return candidate

