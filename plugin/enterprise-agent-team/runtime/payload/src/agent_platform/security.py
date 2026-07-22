"""Deterministic memory-write redaction gate.

This author-owned implementation is shared with the ai-reflect component. It remains a
defense-in-depth check; source deny-lists and secret-manager controls are still required.
"""

from __future__ import annotations

import re

from .errors import PolicyViolationError


_SENSITIVE_PATTERNS = [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("generic_api_key", re.compile(r"\bsk-(?!ant-)[A-Za-z0-9_-]{20,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("bearer", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}\b", re.IGNORECASE)),
    (
        "generic_assignment",
        re.compile(
            r"\b(?:api[_-]?key|secret|password|passwd|token|access[_-]?key)\b"
            r"\s*[:=]\s*(?:['\"][^'\"]{4,}['\"]|[^\s'\"]{6,})",
            re.IGNORECASE,
        ),
    ),
]


def assert_no_sensitive_data(text: str) -> None:
    hits = [name for name, pattern in _SENSITIVE_PATTERNS if pattern.search(text)]
    if hits:
        raise PolicyViolationError(
            "memory write blocked by deterministic redaction gate: " + ", ".join(sorted(hits))
        )
