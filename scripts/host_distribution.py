from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ADAPTER_CONFIG = PROJECT_ROOT / "packaging" / "host-adapters.json"
PACKAGE_MANIFEST_NAME = "host-package.json"
PACKAGE_MANIFEST_SCHEMA_VERSION = "1.1.0"
FORBIDDEN_MANIFEST_NAMES = {".mcp.json", ".app.json"}
HOST_NAMES = ("claude", "codex")
COMPANION_SKILL_NAMES = (
    "extension-plugin-factory",
    "extension-skill-factory",
    "workflow-framework-advisor",
)


class HostDistributionError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_sha256(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _load_json_object(path: Path, *, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise HostDistributionError(f"cannot read {label}: {path}: {error}") from error
    if not isinstance(value, dict):
        raise HostDistributionError(f"{label} is not an object: {path}")
    return value


def _safe_relative(value: object, *, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise HostDistributionError(f"{label} must be a non-empty relative path")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or value != path.as_posix():
        raise HostDistributionError(f"{label} is unsafe: {value}")
    return value


def load_adapter_config(path: Path = DEFAULT_ADAPTER_CONFIG) -> dict[str, Any]:
    config = _load_json_object(path, label="host adapter config")
    required = {
        "schema_version",
        "package_name",
        "canonical_skill_path",
        "runtime_path",
        "plugin_manifest_path",
        "hosts",
    }
    if set(config) != required:
        raise HostDistributionError(
            "host adapter config keys do not match the controlled schema"
        )
    if config["schema_version"] != "1.0.0":
        raise HostDistributionError("unsupported host adapter schema version")
    if config["package_name"] != "enterprise-agent-team":
        raise HostDistributionError("unexpected host package name")
    for key in ("canonical_skill_path", "runtime_path", "plugin_manifest_path"):
        _safe_relative(config[key], label=key)
    hosts = config.get("hosts")
    if not isinstance(hosts, dict) or tuple(sorted(hosts)) != HOST_NAMES:
        raise HostDistributionError("host adapters must define exactly claude and codex")
    required_host_keys = {
        "display_name",
        "cli_commands",
        "global_skill_path",
        "include_openai_metadata",
        "invocation_hint",
        "supported_surface",
        "unsupported_surface",
    }
    for host_name, host in hosts.items():
        if not isinstance(host, dict) or set(host) != required_host_keys:
            raise HostDistributionError(f"invalid adapter fields for host {host_name}")
        _safe_relative(host["global_skill_path"], label=f"{host_name}.global_skill_path")
        commands = host.get("cli_commands")
        if not isinstance(commands, list) or not commands:
            raise HostDistributionError(f"host {host_name} has no CLI detection command")
        if not all(
            isinstance(command, str)
            and re.fullmatch(r"[a-z][a-z0-9_-]*", command)
            for command in commands
        ):
            raise HostDistributionError(f"host {host_name} has an invalid CLI command")
        if not isinstance(host.get("include_openai_metadata"), bool):
            raise HostDistributionError(
                f"host {host_name} include_openai_metadata must be boolean"
            )
        for key in (
            "display_name",
            "invocation_hint",
            "supported_surface",
            "unsupported_surface",
        ):
            if not isinstance(host.get(key), str) or not host[key].strip():
                raise HostDistributionError(f"host {host_name} has an invalid {key}")
    return config


def _resolve_source(root: Path, relative: str, *, label: str) -> Path:
    root = root.expanduser().resolve()
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise HostDistributionError(f"{label} escapes the project root") from error
    if not candidate.exists() or candidate.is_symlink():
        raise HostDistributionError(f"{label} is missing or unsafe: {candidate}")
    return candidate


def _plugin_version(project_root: Path, config: dict[str, Any]) -> str:
    path = _resolve_source(
        project_root,
        str(config["plugin_manifest_path"]),
        label="plugin manifest",
    )
    manifest = _load_json_object(path, label="plugin manifest")
    version = manifest.get("version")
    if not isinstance(version, str) or not version:
        raise HostDistributionError("plugin manifest has no version")
    return version.split("+", 1)[0]


def _validate_runtime_relative(value: object) -> str:
    if not isinstance(value, str) or not value.startswith("payload/"):
        raise HostDistributionError("runtime manifest contains an invalid path")
    return _safe_relative(value, label="runtime manifest path")


def verify_runtime_tree(runtime_root: Path) -> dict[str, Any]:
    runtime_root = runtime_root.expanduser().resolve()
    if not runtime_root.is_dir() or runtime_root.is_symlink():
        raise HostDistributionError("runtime root is missing or unsafe")
    manifest = _load_json_object(
        runtime_root / "runtime-manifest.json",
        label="runtime manifest",
    )
    if manifest.get("schema_version") != "1.1.0":
        raise HostDistributionError("unsupported runtime manifest version")
    if manifest.get("self_contained_runtime") is not True:
        raise HostDistributionError("runtime must include its Python environment")
    python_runtime = manifest.get("python_runtime")
    if not isinstance(python_runtime, dict):
        raise HostDistributionError("runtime Python metadata is missing")
    python_executable = _validate_runtime_relative(python_runtime.get("executable"))
    raw_files = manifest.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        raise HostDistributionError("runtime manifest has no files")
    expected: dict[str, dict[str, Any]] = {}
    for raw_entry in raw_files:
        if not isinstance(raw_entry, dict):
            raise HostDistributionError("runtime manifest file entry is not an object")
        relative = _validate_runtime_relative(raw_entry.get("path"))
        if relative in expected:
            raise HostDistributionError(f"duplicate runtime path: {relative}")
        expected[relative] = raw_entry
    actual: dict[str, Path] = {}
    payload_root = runtime_root / "payload"
    if not payload_root.is_dir() or payload_root.is_symlink():
        raise HostDistributionError("runtime payload is missing or unsafe")
    for candidate in sorted(payload_root.rglob("*")):
        if candidate.is_symlink():
            raise HostDistributionError(f"runtime contains a symbolic link: {candidate}")
        if candidate.is_file():
            actual[candidate.relative_to(runtime_root).as_posix()] = candidate
        elif not candidate.is_dir():
            raise HostDistributionError(f"runtime contains an unsupported entry: {candidate}")
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))[:5]
        extra = sorted(set(actual) - set(expected))[:5]
        raise HostDistributionError(
            f"runtime file set mismatch; missing={missing} extra={extra}"
        )
    if python_executable not in actual or not os.access(actual[python_executable], os.X_OK):
        raise HostDistributionError("self-contained Python executable is unavailable")
    for relative, entry in expected.items():
        candidate = actual[relative]
        size = entry.get("size")
        digest = entry.get("sha256")
        if not isinstance(size, int) or size < 0:
            raise HostDistributionError(f"invalid runtime size: {relative}")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise HostDistributionError(f"invalid runtime hash: {relative}")
        if candidate.stat().st_size != size or _sha256(candidate) != digest:
            raise HostDistributionError(f"runtime integrity check failed: {relative}")
    if manifest.get("bundle_digest") != _canonical_sha256(raw_files):
        raise HostDistributionError("runtime bundle digest does not match its file list")
    if manifest.get("network_required_at_install") is not False:
        raise HostDistributionError("runtime must not require network access at install")
    if manifest.get("mcp_used") is not False:
        raise HostDistributionError("runtime must not use MCP")
    return manifest


def _copy_controlled_tree(source: Path, target: Path) -> None:
    if source.is_symlink() or not source.is_dir():
        raise HostDistributionError(f"source tree is missing or unsafe: {source}")
    target.mkdir(parents=True, exist_ok=False)
    for candidate in sorted(source.rglob("*")):
        relative = candidate.relative_to(source)
        if "__pycache__" in relative.parts or candidate.suffix in {".pyc", ".pyo"}:
            continue
        destination = target / relative
        if candidate.is_symlink():
            raise HostDistributionError(f"source tree contains a symbolic link: {candidate}")
        if candidate.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
        elif candidate.is_file():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(candidate, destination)
        else:
            raise HostDistributionError(f"source tree contains an unsupported entry: {candidate}")


def _render_skill(source: Path, host_name: str, adapter: dict[str, Any]) -> str:
    content = source.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(?P<frontmatter>.*?)\n---\n", content, re.DOTALL)
    if match is None:
        raise HostDistributionError("canonical Skill has invalid frontmatter")
    frontmatter = match.group("frontmatter")
    if len(re.findall(r"^name:", frontmatter, re.MULTILINE)) != 1:
        raise HostDistributionError("canonical Skill must define exactly one name")
    if len(re.findall(r"^description:", frontmatter, re.MULTILINE)) != 1:
        raise HostDistributionError("canonical Skill must define exactly one description")
    frontmatter = re.sub(
        r"^name:.*$",
        "name: enterprise-agent-team",
        frontmatter,
        count=1,
        flags=re.MULTILINE,
    )
    body = content[match.end() :]
    provenance = "<!-- Canonical source: enterprise-delivery Skill. -->\n\n"
    boundary = (
        "## Host boundary\n\n"
        f"Run this Skill only in {adapter['supported_surface']}. "
        f"Do not claim support for {adapter['unsupported_surface']}. "
        "Use the local fixed Host Client and bundled runtime; do not create MCP "
        "servers, remote execution proxies or API-provider configuration.\n\n"
        f"Native invocation hint: {adapter['invocation_hint']}.\n\n"
    )
    heading_end = body.find("\n", body.find("# "))
    if heading_end < 0:
        raise HostDistributionError("canonical Skill has no top-level heading")
    body = body[: heading_end + 1] + "\n" + boundary + body[heading_end + 1 :]
    return f"---\n{frontmatter}\n---\n{provenance}{body}"


def _render_openai_yaml(adapter: dict[str, Any]) -> str:
    return (
        "interface:\n"
        "  display_name: \"Enterprise Agent Team\"\n"
        "  short_description: \"Run a durable regulated AI delivery lifecycle\"\n"
        "  default_prompt: \"Use $enterprise-agent-team to run my software idea "
        "through the governed Graph and durable 15-stage lifecycle, stopping for "
        "my explicit gate decisions.\"\n"
    )


def _render_wrapper() -> str:
    return """#!/bin/sh
set -eu
PACKAGE_ROOT=$(CDPATH= cd -P -- "$(dirname -- "$0")/.." && pwd)
PYTHON="$PACKAGE_ROOT/runtime/payload/python/bin/python3.12"
if [ ! -x "$PYTHON" ]; then
  printf '%s\\n' 'The self-contained Enterprise Agent Team runtime is missing or not executable.' >&2
  exit 1
fi
exec "$PYTHON" -B -I "$PACKAGE_ROOT/scripts/agent_team_client.py" "$@"
"""


def _package_files(package_root: Path) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for candidate in sorted(package_root.rglob("*")):
        if candidate.is_symlink():
            raise HostDistributionError(f"host package contains a symbolic link: {candidate}")
        if not candidate.is_file() or candidate.name == PACKAGE_MANIFEST_NAME:
            continue
        relative = candidate.relative_to(package_root).as_posix()
        entries.append(
            {
                "path": relative,
                "size": candidate.stat().st_size,
                "sha256": _sha256(candidate),
            }
        )
    return entries


def build_host_package(
    host_name: str,
    package_root: Path,
    *,
    project_root: Path = PROJECT_ROOT,
    adapter_config: Path = DEFAULT_ADAPTER_CONFIG,
) -> dict[str, Any]:
    adapter_config = adapter_config.expanduser().resolve()
    config = load_adapter_config(adapter_config)
    hosts = config["hosts"]
    if host_name not in hosts:
        raise HostDistributionError(f"unsupported host: {host_name}")
    adapter = hosts[host_name]
    project_root = project_root.expanduser().resolve()
    skill_source = _resolve_source(
        project_root,
        str(config["canonical_skill_path"]),
        label="canonical Skill",
    )
    runtime_source = _resolve_source(
        project_root,
        str(config["runtime_path"]),
        label="runtime source",
    )
    runtime_manifest = verify_runtime_tree(runtime_source)
    package_root = package_root.expanduser().resolve()
    if package_root.exists():
        shutil.rmtree(package_root)
    package_root.mkdir(parents=True)
    (package_root / "SKILL.md").write_text(
        _render_skill(skill_source / "SKILL.md", host_name, adapter),
        encoding="utf-8",
    )
    for directory in ("scripts", "references"):
        _copy_controlled_tree(skill_source / directory, package_root / directory)
    plugin_skills_root = skill_source.parent
    bundled_skills_root = package_root / "bundled-skills"
    bundled_skills_root.mkdir()
    for skill_name in COMPANION_SKILL_NAMES:
        source = plugin_skills_root / skill_name
        target = bundled_skills_root / skill_name
        _copy_controlled_tree(source, target)
        if host_name == "claude":
            metadata = target / "agents"
            if metadata.exists():
                shutil.rmtree(metadata)
    if adapter["include_openai_metadata"]:
        metadata_dir = package_root / "agents"
        metadata_dir.mkdir()
        (metadata_dir / "openai.yaml").write_text(
            _render_openai_yaml(adapter),
            encoding="utf-8",
        )
    bin_dir = package_root / "bin"
    bin_dir.mkdir()
    wrapper = bin_dir / "enterprise-agent-team"
    wrapper.write_text(_render_wrapper(), encoding="utf-8")
    wrapper.chmod(0o700)
    _copy_controlled_tree(runtime_source, package_root / "runtime")
    files = _package_files(package_root)
    manifest: dict[str, Any] = {
        "schema_version": PACKAGE_MANIFEST_SCHEMA_VERSION,
        "package_name": config["package_name"],
        "package_version": _plugin_version(project_root, config),
        "host": host_name,
        "host_display_name": adapter["display_name"],
        "skill_name": "enterprise-agent-team",
        "companion_skill_names": list(COMPANION_SKILL_NAMES),
        "runtime_version": runtime_manifest["runtime_version"],
        "runtime_bundle_digest": runtime_manifest["bundle_digest"],
        "self_contained_runtime": runtime_manifest.get("self_contained_runtime") is True,
        "adapter_config_sha256": _sha256(adapter_config),
        "package_digest": _canonical_sha256(files),
        "network_required_at_install": False,
        "mcp_used": False,
        "supported_surface": adapter["supported_surface"],
        "unsupported_surface": adapter["unsupported_surface"],
        "files": files,
    }
    (package_root / PACKAGE_MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    verify_host_package(package_root, expected_host=host_name)
    return manifest


def verify_host_package(
    package_root: Path,
    *,
    expected_host: str | None = None,
) -> dict[str, Any]:
    package_root = package_root.expanduser().resolve()
    if not package_root.is_dir() or package_root.is_symlink():
        raise HostDistributionError("host package root is missing or unsafe")
    manifest = _load_json_object(
        package_root / PACKAGE_MANIFEST_NAME,
        label="host package manifest",
    )
    if manifest.get("schema_version") != PACKAGE_MANIFEST_SCHEMA_VERSION:
        raise HostDistributionError("unsupported host package manifest version")
    if manifest.get("package_name") != "enterprise-agent-team":
        raise HostDistributionError("unexpected host package name")
    host_name = manifest.get("host")
    if host_name not in HOST_NAMES or (
        expected_host is not None and host_name != expected_host
    ):
        raise HostDistributionError("host package target does not match")
    if manifest.get("network_required_at_install") is not False:
        raise HostDistributionError("host package must install without network access")
    if manifest.get("mcp_used") is not False:
        raise HostDistributionError("host package must not use MCP")
    if manifest.get("self_contained_runtime") is not True:
        raise HostDistributionError("host package must contain its own runtime")
    raw_files = manifest.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        raise HostDistributionError("host package manifest has no files")
    expected: dict[str, dict[str, Any]] = {}
    for raw_entry in raw_files:
        if not isinstance(raw_entry, dict):
            raise HostDistributionError("host package file entry is not an object")
        relative = _safe_relative(raw_entry.get("path"), label="host package path")
        if relative in expected:
            raise HostDistributionError(f"duplicate host package path: {relative}")
        expected[relative] = raw_entry
    actual: dict[str, Path] = {}
    for candidate in sorted(package_root.rglob("*")):
        if candidate.is_symlink():
            raise HostDistributionError(f"host package contains a symbolic link: {candidate}")
        if candidate.is_file() and candidate.name != PACKAGE_MANIFEST_NAME:
            actual[candidate.relative_to(package_root).as_posix()] = candidate
        elif not candidate.is_file() and not candidate.is_dir():
            raise HostDistributionError(f"host package contains an unsupported entry: {candidate}")
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))[:5]
        extra = sorted(set(actual) - set(expected))[:5]
        raise HostDistributionError(
            f"host package file set mismatch; missing={missing} extra={extra}"
        )
    for relative, entry in expected.items():
        candidate = actual[relative]
        size = entry.get("size")
        digest = entry.get("sha256")
        if not isinstance(size, int) or size < 0:
            raise HostDistributionError(f"invalid host package size: {relative}")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise HostDistributionError(f"invalid host package hash: {relative}")
        if candidate.stat().st_size != size or _sha256(candidate) != digest:
            raise HostDistributionError(f"host package integrity check failed: {relative}")
    if manifest.get("package_digest") != _canonical_sha256(raw_files):
        raise HostDistributionError("host package digest does not match its file list")
    for candidate in package_root.rglob("*"):
        if candidate.name in FORBIDDEN_MANIFEST_NAMES or candidate.name.endswith(
            ".app.json"
        ):
            raise HostDistributionError(f"forbidden host manifest found: {candidate}")
    runtime_manifest = verify_runtime_tree(package_root / "runtime")
    if runtime_manifest.get("runtime_version") != manifest.get("runtime_version"):
        raise HostDistributionError("host package runtime version mismatch")
    if runtime_manifest.get("bundle_digest") != manifest.get("runtime_bundle_digest"):
        raise HostDistributionError("host package runtime digest mismatch")
    skill_text = (package_root / "SKILL.md").read_text(encoding="utf-8")
    if not re.search(r"^name: enterprise-agent-team$", skill_text, re.MULTILINE):
        raise HostDistributionError("installed Skill name does not match its folder")
    metadata = package_root / "agents" / "openai.yaml"
    if host_name == "codex" and not metadata.is_file():
        raise HostDistributionError("Codex host package has no OpenAI metadata")
    if host_name == "claude" and metadata.exists():
        raise HostDistributionError("Claude host package must not include OpenAI metadata")
    companion_names = manifest.get("companion_skill_names")
    if companion_names != list(COMPANION_SKILL_NAMES):
        raise HostDistributionError("host package companion Skill registry does not match")
    for skill_name in COMPANION_SKILL_NAMES:
        skill_root = package_root / "bundled-skills" / skill_name
        skill_document = skill_root / "SKILL.md"
        if not skill_document.is_file():
            raise HostDistributionError(f"companion Skill is missing: {skill_name}")
        text = skill_document.read_text(encoding="utf-8")
        if not re.search(rf"^name: {re.escape(skill_name)}$", text, re.MULTILINE):
            raise HostDistributionError(f"companion Skill name does not match: {skill_name}")
        companion_metadata = skill_root / "agents" / "openai.yaml"
        if host_name == "codex" and not companion_metadata.is_file():
            raise HostDistributionError(f"Codex companion Skill metadata is missing: {skill_name}")
        if host_name == "claude" and companion_metadata.exists():
            raise HostDistributionError(f"Claude companion Skill contains Codex metadata: {skill_name}")
    return manifest


def _make_read_only(root: Path) -> None:
    for candidate in sorted(root.rglob("*"), reverse=True):
        if candidate.is_symlink():
            raise HostDistributionError(f"cannot freeze symbolic link: {candidate}")
        if candidate.is_dir():
            candidate.chmod(0o500)
        else:
            executable = bool(candidate.stat().st_mode & 0o100)
            candidate.chmod(0o500 if executable else 0o400)
    root.chmod(0o500)


def _atomic_write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{uuid.uuid4().hex}")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.chmod(0o600)
    os.replace(temporary, path)


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


def install_host_package(
    host_name: str,
    *,
    home: Path,
    state_root: Path | None = None,
    project_root: Path = PROJECT_ROOT,
    adapter_config: Path = DEFAULT_ADAPTER_CONFIG,
) -> dict[str, Any]:
    config = load_adapter_config(adapter_config)
    if host_name not in config["hosts"]:
        raise HostDistributionError(f"unsupported host: {host_name}")
    adapter = config["hosts"][host_name]
    home = home.expanduser().resolve()
    state_root = (
        state_root.expanduser().resolve()
        if state_root is not None
        else home / ".enterprise-agent-team"
    )
    packages_root = state_root / "host-packages" / host_name
    discovery_path = home / str(adapter["global_skill_path"])
    discovery_root = discovery_path.parent
    discovery_paths = {
        "enterprise-agent-team": discovery_path,
        **{
            skill_name: discovery_root / skill_name
            for skill_name in COMPANION_SKILL_NAMES
        },
    }
    for skill_name, candidate in discovery_paths.items():
        if candidate.exists() and not candidate.is_symlink():
            raise HostDistributionError(
                f"refusing to replace an unmanaged host Skill directory: {candidate}"
            )
        if candidate.is_symlink():
            try:
                current_target = candidate.resolve(strict=True)
            except OSError as error:
                raise HostDistributionError(
                    f"refusing to replace a broken host Skill link: {candidate}"
                ) from error
            if not _is_within(current_target, packages_root):
                raise HostDistributionError(
                    f"refusing to replace unmanaged Skill link for {skill_name}"
                )
    staging_root = packages_root / f".staging-{uuid.uuid4().hex}"
    staging_package = staging_root / config["package_name"]
    packages_root.mkdir(parents=True, exist_ok=True)
    manifest = build_host_package(
        host_name,
        staging_package,
        project_root=project_root,
        adapter_config=adapter_config,
    )
    package_id = (
        f"{manifest['package_version']}-{str(manifest['package_digest'])[:16]}"
    )
    installed_package = packages_root / package_id
    installed_now = False
    if installed_package.exists():
        verify_host_package(installed_package, expected_host=host_name)
        shutil.rmtree(staging_root)
    else:
        os.replace(staging_package, installed_package)
        staging_root.rmdir()
        _make_read_only(installed_package)
        installed_now = True
    discovery_root.mkdir(parents=True, exist_ok=True)
    targets = {
        "enterprise-agent-team": installed_package,
        **{
            skill_name: installed_package / "bundled-skills" / skill_name
            for skill_name in COMPANION_SKILL_NAMES
        },
    }
    for skill_name, candidate in discovery_paths.items():
        temporary_link = candidate.with_name(
            f".{candidate.name}.tmp-{uuid.uuid4().hex}"
        )
        os.symlink(targets[skill_name], temporary_link, target_is_directory=True)
        os.replace(temporary_link, candidate)
    receipt = {
        "schema_version": "1.0.0",
        "host": host_name,
        "package_id": package_id,
        "package_path": str(installed_package),
        "discovery_path": str(discovery_path),
        "discovery_paths": {
            name: str(path) for name, path in discovery_paths.items()
        },
        "package_digest": manifest["package_digest"],
        "runtime_version": manifest["runtime_version"],
        "runtime_bundle_digest": manifest["runtime_bundle_digest"],
        "network_used": False,
        "mcp_used": False,
    }
    _atomic_write_json(state_root / "host-installs" / f"{host_name}.json", receipt)
    return {
        **receipt,
        "installed": installed_now,
        "status": "installed",
        "invocation_hint": adapter["invocation_hint"],
        "new_session_required": True,
    }


def verify_installed_host(
    host_name: str,
    *,
    home: Path,
    state_root: Path | None = None,
    adapter_config: Path = DEFAULT_ADAPTER_CONFIG,
) -> dict[str, Any]:
    config = load_adapter_config(adapter_config)
    if host_name not in config["hosts"]:
        raise HostDistributionError(f"unsupported host: {host_name}")
    adapter = config["hosts"][host_name]
    home = home.expanduser().resolve()
    state_root = (
        state_root.expanduser().resolve()
        if state_root is not None
        else home / ".enterprise-agent-team"
    )
    discovery_path = home / str(adapter["global_skill_path"])
    if not discovery_path.is_symlink():
        raise HostDistributionError(f"host Skill is not installed: {discovery_path}")
    installed_package = discovery_path.resolve(strict=True)
    packages_root = state_root / "host-packages" / host_name
    if not _is_within(installed_package, packages_root):
        raise HostDistributionError("host Skill link points outside managed package state")
    manifest = verify_host_package(installed_package, expected_host=host_name)
    discovery_paths = {
        "enterprise-agent-team": discovery_path,
        **{
            skill_name: discovery_path.parent / skill_name
            for skill_name in COMPANION_SKILL_NAMES
        },
    }
    for skill_name, candidate in discovery_paths.items():
        if not candidate.is_symlink():
            raise HostDistributionError(f"host Skill is not installed: {candidate}")
        target = candidate.resolve(strict=True)
        if not _is_within(target, packages_root):
            raise HostDistributionError(f"host Skill link escapes package state: {skill_name}")
    return {
        "status": "ok",
        "host": host_name,
        "discovery_path": str(discovery_path),
        "discovery_paths": {
            name: str(path) for name, path in discovery_paths.items()
        },
        "package_path": str(installed_package),
        "package_version": manifest["package_version"],
        "package_digest": manifest["package_digest"],
        "runtime_version": manifest["runtime_version"],
        "runtime_bundle_digest": manifest["runtime_bundle_digest"],
        "network_used": False,
        "mcp_used": False,
    }


def uninstall_host_package(
    host_name: str,
    *,
    home: Path,
    state_root: Path | None = None,
    adapter_config: Path = DEFAULT_ADAPTER_CONFIG,
    apply: bool = False,
) -> dict[str, Any]:
    config = load_adapter_config(adapter_config)
    if host_name not in config["hosts"]:
        raise HostDistributionError(f"unsupported host: {host_name}")
    home = home.expanduser().resolve()
    state_root = (
        state_root.expanduser().resolve()
        if state_root is not None
        else home / ".enterprise-agent-team"
    )
    adapter = config["hosts"][host_name]
    discovery_path = home / str(adapter["global_skill_path"])
    receipt_path = state_root / "host-installs" / f"{host_name}.json"
    action = {
        "host": host_name,
        "discovery_path": str(discovery_path),
        "receipt_path": str(receipt_path),
        "preserve_packages": True,
        "apply": apply,
    }
    if not apply:
        return {**action, "status": "preview"}
    discovery_paths = (
        discovery_path,
        *(discovery_path.parent / name for name in COMPANION_SKILL_NAMES),
    )
    packages_root = state_root / "host-packages" / host_name
    for candidate in discovery_paths:
        if candidate.exists() and not candidate.is_symlink():
            raise HostDistributionError(
                f"refusing to remove an unmanaged host Skill directory: {candidate}"
            )
        if candidate.is_symlink():
            target = candidate.resolve(strict=True)
            if not _is_within(target, packages_root):
                raise HostDistributionError("host Skill link points outside managed package state")
            candidate.unlink()
    if receipt_path.exists():
        receipt_path.unlink()
    return {**action, "status": "uninstalled"}


def detect_hosts(config: dict[str, Any]) -> list[str]:
    detected: list[str] = []
    for host_name in HOST_NAMES:
        adapter = config["hosts"][host_name]
        if any(shutil.which(command) for command in adapter["cli_commands"]):
            detected.append(host_name)
    return detected


def set_tree_writable(root: Path) -> None:
    """Test and maintenance helper for removing immutable generated packages."""
    if not root.exists():
        return
    root.chmod(0o700)
    for candidate in root.rglob("*"):
        if not candidate.is_symlink():
            candidate.chmod(0o700 if candidate.is_dir() else 0o600)
