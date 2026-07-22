#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
from packaging.requirements import Requirement


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLUGIN_ROOT = PROJECT_ROOT / "plugin" / "enterprise-agent-team"
ARCHITECTURE_DOCUMENT = (
    PROJECT_ROOT / "docs" / "AI-Agent-架构与多智能体协作系统开发说明.md"
)
ARCHITECTURE_LOCK_SHA256 = (
    "ca66aef6c83b4ceed6f9c54cbae8bc999675afbf3c7ffb4261d967e7435b6d45"
)
PRODUCT_GOAL_DOCUMENT = PROJECT_ROOT / "docs" / "SOLO_OWNER_END_TO_END_PRODUCT_GOAL.md"
PRODUCT_GOAL_LOCK_SHA256 = (
    "f8200cd9f317f4faf689a1bfc6b44070b820881185678a78c1b2e07b9ffebd75"
)
PROJECT_GOVERNANCE = PROJECT_ROOT / "governance" / "project-governance.yaml"
SOURCE_ITEMS = (
    (PROJECT_ROOT / "src" / "agent_platform", Path("src/agent_platform")),
    (PROJECT_ROOT / "registries", Path("registries")),
    (PROJECT_ROOT / "governance", Path("governance")),
    (PROJECT_ROOT / "agent-definitions", Path("agent-definitions")),
    (PROJECT_ROOT / "agent-skills", Path("agent-skills")),
    (PROJECT_ROOT / "schemas", Path("schemas")),
    (PROJECT_ROOT / "scripts" / "extension_factory.py", Path("scripts/extension_factory.py")),
    (PROJECT_ROOT / "LICENSE", Path("LICENSE")),
    (PROJECT_ROOT / "THIRD_PARTY_NOTICES.md", Path("THIRD_PARTY_NOTICES.md")),
    (
        PROJECT_ROOT / "THIRD_PARTY_LICENSES",
        Path("THIRD_PARTY_LICENSES"),
    ),
    (
        ARCHITECTURE_DOCUMENT,
        Path("docs/AI-Agent-架构与多智能体协作系统开发说明.md"),
    ),
    (
        PRODUCT_GOAL_DOCUMENT,
        Path("docs/SOLO_OWNER_END_TO_END_PRODUCT_GOAL.md"),
    ),
    (
        PROJECT_ROOT / "docs" / "WORKFLOW_COMPOSITION_GUIDE.md",
        Path("docs/WORKFLOW_COMPOSITION_GUIDE.md"),
    ),
    (
        PROJECT_ROOT / "docs" / "PROJECT_ISOLATION.md",
        Path("docs/PROJECT_ISOLATION.md"),
    ),
    (
        PROJECT_ROOT / "docs" / "zh" / "PROJECT_ISOLATION.md",
        Path("docs/zh/PROJECT_ISOLATION.md"),
    ),
    (
        PROJECT_ROOT / "docs" / "en",
        Path("docs/en"),
    ),
    (
        PROJECT_ROOT / "docs" / "README.md",
        Path("docs/README.md"),
    ),
    (PROJECT_ROOT / "pyproject.toml", Path("pyproject.toml")),
    (PROJECT_ROOT / "uv.lock", Path("uv.lock")),
    (PROJECT_ROOT / "packaging" / "runtime_launcher.py", Path("runtime_launcher.py")),
)
SKIPPED_NAMES = {
    ".pytest_cache",
    "__pycache__",
    ".DS_Store",
}
FORBIDDEN_NAMES = {".data", ".env", ".git", ".venv"}
SKIPPED_SUFFIXES = {".pyc", ".pyo"}
PYTHON_RUNTIME_SKIP_NAMES = {
    "__pycache__",
    "ensurepip",
    "idlelib",
    "itcl4.3.5",
    "site-packages",
    "tcl9",
    "tcl9.0",
    "test",
    "tests",
    "thread3.0.4",
    "tk9.0",
    "tkinter",
    "turtledemo",
}
PYTHON_RUNTIME_SKIP_FILES = {
    "_ctypes_test.cpython-312-darwin.so",
    "_tkinter.cpython-312-darwin.so",
    "libtcl9.0.dylib",
    "libtcl9tk9.0.dylib",
}
VENDOR_RUNTIME_SKIP_PATHS = {
    "annotated_types/test_cases.py",
}
BUILD_USER_HOME_PATTERN = re.compile(
    re.escape(b"/" + b"Users/") + rb"[A-Za-z0-9._-]+"
)
BUILD_TEMP_PATH_PATTERN = re.compile(
    rb"/(?:private/)?" + re.escape(b"var/folders/") + rb"[A-Za-z0-9._/-]+"
)
FORBIDDEN_SUFFIXES = {
    ".db",
    ".key",
    ".p12",
    ".pem",
    ".sqlite",
    ".sqlite3",
}


class BundleBuildError(RuntimeError):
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


def _same_size_marker(marker: bytes, matched: bytes) -> bytes:
    if len(marker) > len(matched):
        raise BundleBuildError("build path marker exceeds the matched path length")
    return marker + (b"_" * (len(matched) - len(marker)))


def _scrub_embedded_build_paths(root: Path) -> None:
    modified_macho: list[Path] = []
    for candidate in sorted(root.rglob("*")):
        if not candidate.is_file():
            continue
        content = candidate.read_bytes()
        scrubbed = BUILD_USER_HOME_PATTERN.sub(
            lambda match: _same_size_marker(b"/build", match.group(0)),
            content,
        )
        scrubbed = BUILD_TEMP_PATH_PATTERN.sub(
            lambda match: _same_size_marker(b"/build/tmp", match.group(0)),
            scrubbed,
        )
        if scrubbed == content:
            continue
        candidate.write_bytes(scrubbed)
        if candidate.suffix in {".dylib", ".so"}:
            modified_macho.append(candidate)

    for candidate in modified_macho:
        subprocess.run(
            ["/usr/bin/codesign", "--force", "--sign", "-", str(candidate)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
        )

    leaked: list[str] = []
    for candidate in sorted(root.rglob("*")):
        if not candidate.is_file():
            continue
        content = candidate.read_bytes()
        if BUILD_USER_HOME_PATTERN.search(content) or BUILD_TEMP_PATH_PATTERN.search(content):
            leaked.append(candidate.relative_to(root).as_posix())
    if leaked:
        raise BundleBuildError(
            f"runtime retains upstream build-machine paths: {leaked[:5]}"
        )


def _platform_target() -> tuple[str, str, str]:
    system = platform.system().lower()
    machine = platform.machine().lower()
    normalized_machine = {"aarch64": "arm64", "amd64": "x86_64"}.get(
        machine, machine
    )
    if system != "darwin" or normalized_machine not in {"arm64", "x86_64"}:
        raise BundleBuildError(
            "the current sandbox runtime is supported only on macOS arm64/x86_64"
        )
    uv_platform = (
        "aarch64-apple-darwin"
        if normalized_machine == "arm64"
        else "x86_64-apple-darwin"
    )
    return system, normalized_machine, uv_platform


def _read_runtime_version() -> str:
    content = (PROJECT_ROOT / "src" / "agent_platform" / "__init__.py").read_text(
        encoding="utf-8"
    )
    match = re.search(r'^__version__\s*=\s*"([^"]+)"$', content, re.MULTILINE)
    if match is None:
        raise BundleBuildError("cannot read platform runtime version")
    return match.group(1)


def _verify_governance_locks() -> None:
    try:
        governance = yaml.safe_load(PROJECT_GOVERNANCE.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise BundleBuildError(f"project governance is unreadable: {error}") from error
    if not isinstance(governance, dict):
        raise BundleBuildError("project governance must be a YAML object")
    architecture = governance.get("architecture_standard")
    product_goal = governance.get("product_goal")
    skill_policy = governance.get("skill_policy")
    if not isinstance(architecture, dict) or not isinstance(product_goal, dict):
        raise BundleBuildError("project governance document locks are missing")
    if architecture.get("version") != "2.6":
        raise BundleBuildError("project governance architecture version is stale")
    if architecture.get("sha256") != ARCHITECTURE_LOCK_SHA256:
        raise BundleBuildError("project governance architecture hash is stale")
    if product_goal.get("sha256") != PRODUCT_GOAL_LOCK_SHA256:
        raise BundleBuildError("project governance product goal hash is stale")
    if not isinstance(skill_policy, dict) or skill_policy.get("creator") != (
        "enterprise-extension-skill-factory-v1"
    ):
        raise BundleBuildError("project governance does not select the original Skill factory")


def _validate_source_path(path: Path) -> None:
    if path.is_symlink():
        raise BundleBuildError(f"symbolic links are forbidden in runtime bundles: {path}")
    if any(part in FORBIDDEN_NAMES or part.startswith(".env.") for part in path.parts):
        raise BundleBuildError(f"cache, state or secret path is forbidden: {path}")
    lowered = path.name.lower()
    if any(lowered.endswith(suffix) for suffix in FORBIDDEN_SUFFIXES):
        raise BundleBuildError(f"state, key or generated file is forbidden: {path}")


def _skip_source_path(path: Path) -> bool:
    return any(part in SKIPPED_NAMES for part in path.parts) or any(
        path.name.lower().endswith(suffix) for suffix in SKIPPED_SUFFIXES
    )


def _copy_source(source: Path, destination: Path) -> None:
    if not source.exists():
        raise BundleBuildError(f"required runtime source is missing: {source}")
    _validate_source_path(source)
    if source.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        return
    destination.mkdir(parents=True, exist_ok=True)
    for candidate in sorted(source.rglob("*")):
        if _skip_source_path(candidate):
            continue
        _validate_source_path(candidate)
        relative = candidate.relative_to(source)
        target = destination / relative
        if candidate.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif candidate.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(candidate, target)
        else:
            raise BundleBuildError(f"unsupported filesystem entry: {candidate}")


def _relocate_python_runtime(
    destination: Path,
    source_root: Path,
    python_minor: str,
) -> None:
    source_prefix = str(source_root)
    placeholder = "__ENTERPRISE_AGENT_TEAM_PYTHON_PREFIX__"
    sysconfig_files = sorted(
        (destination / "lib" / f"python{python_minor}").glob("_sysconfigdata_*.py")
    )
    if not sysconfig_files:
        raise BundleBuildError("self-contained Python sysconfig data is missing")
    replaced = 0
    postlude = (
        "\nfrom pathlib import Path as _RuntimePath\n"
        "_runtime_prefix = str(_RuntimePath(__file__).resolve().parents[2])\n"
        "build_time_vars = {\n"
        "    key: value.replace(\n"
        f"        {placeholder!r}, _runtime_prefix\n"
        "    ) if isinstance(value, str) else value\n"
        "    for key, value in build_time_vars.items()\n"
        "}\n"
        "del _RuntimePath, _runtime_prefix\n"
    )
    for path in sysconfig_files:
        content = path.read_text(encoding="utf-8")
        count = content.count(source_prefix)
        if count:
            path.write_text(
                content.replace(source_prefix, placeholder) + postlude,
                encoding="utf-8",
                newline="\n",
            )
            replaced += count
    if replaced == 0:
        raise BundleBuildError("self-contained Python sysconfig has no relocatable prefix")

    runtime_library = destination / "lib" / f"libpython{python_minor}.dylib"
    if not runtime_library.is_file():
        raise BundleBuildError("self-contained Python dynamic library is missing")
    subprocess.run(
        [
            "/usr/bin/install_name_tool",
            "-id",
            f"@rpath/libpython{python_minor}.dylib",
            str(runtime_library),
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    subprocess.run(
        ["/usr/bin/codesign", "--force", "--sign", "-", str(runtime_library)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    encoded_prefix = source_prefix.encode("utf-8")
    leaked = []
    for candidate in sorted(destination.rglob("*")):
        if candidate.is_file() and encoded_prefix in candidate.read_bytes():
            leaked.append(candidate.relative_to(destination).as_posix())
    if leaked:
        raise BundleBuildError(
            f"self-contained Python retains local build paths: {leaked[:5]}"
        )


def _copy_self_contained_python(payload_root: Path, python_minor: str) -> dict[str, str]:
    running_minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    if running_minor != python_minor:
        raise BundleBuildError(
            "self-contained Python copy requires the build interpreter to match "
            f"the target minor: running={running_minor} target={python_minor}"
        )
    executable = Path(getattr(sys, "_base_executable", sys.executable)).resolve()
    source_root = executable.parents[1]
    if not executable.is_file() or not (source_root / "lib").is_dir():
        raise BundleBuildError("uv managed Python is missing or incomplete")
    destination = payload_root / "python"
    shutil.copytree(source_root, destination, symlinks=False)
    for name in PYTHON_RUNTIME_SKIP_NAMES:
        for candidate in sorted(destination.rglob(name), reverse=True):
            if candidate.is_dir():
                shutil.rmtree(candidate)
    for name in PYTHON_RUNTIME_SKIP_FILES:
        for candidate in destination.rglob(name):
            candidate.unlink()
    for directory in (destination / "include", destination / "share"):
        if directory.exists():
            shutil.rmtree(directory)
    for directory in (destination / "lib").glob("pkgconfig"):
        shutil.rmtree(directory)
    bin_root = destination / "bin"
    runtime_executable = bin_root / f"python{python_minor}"
    if not runtime_executable.is_file():
        raise BundleBuildError("self-contained Python executable is missing after copy")
    for candidate in bin_root.iterdir():
        if candidate != runtime_executable:
            if candidate.is_dir():
                shutil.rmtree(candidate)
            else:
                candidate.unlink()
    for cache in sorted(destination.rglob("__pycache__"), reverse=True):
        shutil.rmtree(cache)
    for generated in destination.rglob("*.py[co]"):
        generated.unlink()
    _relocate_python_runtime(destination, source_root, python_minor)
    _scrub_embedded_build_paths(destination)
    check = subprocess.run(
        [str(runtime_executable), "-B", "-I", "-c", "import json,platform,sys,sysconfig; print(json.dumps({'version': platform.python_version(), 'machine': platform.machine().lower(), 'abi': f'cp{sys.version_info.major}{sys.version_info.minor}', 'prefix': sysconfig.get_config_var('prefix')}))"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    metadata = json.loads(check.stdout)
    if Path(str(metadata["prefix"])).resolve() != destination.resolve():
        raise BundleBuildError("self-contained Python sysconfig prefix is not relocatable")
    return {
        "implementation": "cpython",
        "version": str(metadata["version"]),
        "abi": str(metadata["abi"]),
        "machine": str(metadata["machine"]),
        "executable": runtime_executable.relative_to(payload_root.parent).as_posix(),
    }


def _reset_runtime_directory(plugin_root: Path) -> Path:
    runtime_root = plugin_root / "runtime"
    resolved_plugin = plugin_root.resolve()
    resolved_runtime = runtime_root.resolve()
    if resolved_runtime.parent != resolved_plugin or resolved_runtime.name != "runtime":
        raise BundleBuildError("refusing to reset a runtime path outside the plugin root")
    if runtime_root.exists():
        shutil.rmtree(runtime_root)
    runtime_root.mkdir(parents=True)
    return runtime_root


def _export_requirements(payload_root: Path) -> Path:
    requirements = payload_root / "requirements.lock"
    subprocess.run(
        [
            "uv",
            "export",
            "--no-cache",
            "--frozen",
            "--extra",
            "plugin-runtime",
            "--no-dev",
            "--no-emit-project",
            "--no-header",
            "--no-annotate",
            "--no-hashes",
            "--format",
            "requirements.txt",
            "--output-file",
            str(requirements),
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )
    return requirements


def _build_vendor_tree(
    payload_root: Path,
    requirements: Path,
    python_minor: str,
    uv_platform: str,
    *,
    offline: bool,
) -> str:
    parts = python_minor.split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise BundleBuildError(f"invalid Python minor version: {python_minor}")
    abi = f"cp{parts[0]}{parts[1]}"
    target = payload_root / "vendor" / abi
    if offline:
        _copy_installed_vendor(requirements, target, python_minor)
    else:
        command = [
            "uv",
            "pip",
            "install",
            "--no-cache",
            "--no-deps",
            "--target",
            str(target),
            "--python-version",
            python_minor,
            "--python-platform",
            uv_platform,
            "-r",
            str(requirements),
        ]
        subprocess.run(command, cwd=PROJECT_ROOT, check=True)
    lock_file = target / ".lock"
    if lock_file.exists():
        lock_file.unlink()
    for cache in sorted(target.rglob("__pycache__"), reverse=True):
        shutil.rmtree(cache)
    for generated in target.rglob("*.py[co]"):
        generated.unlink()
    return abi


def _copy_installed_vendor(
    requirements: Path,
    target: Path,
    python_minor: str,
) -> None:
    running_minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    if running_minor != python_minor:
        raise BundleBuildError(
            "offline vendor copy requires the build interpreter to match the "
            f"target Python minor: running={running_minor} target={python_minor}"
        )
    target.mkdir(parents=True, exist_ok=False)
    copied_distributions: list[str] = []
    for raw_line in requirements.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.marker is not None and not requirement.marker.evaluate():
            continue
        distribution = importlib.metadata.distribution(requirement.name)
        if distribution.version not in requirement.specifier:
            raise BundleBuildError(
                "offline build environment does not match the locked runtime: "
                f"{requirement.name}=={distribution.version} not in "
                f"{requirement.specifier}"
            )
        site_root = Path(distribution.locate_file("")).resolve()
        files = distribution.files
        if files is None:
            raise BundleBuildError(
                f"installed distribution has no file manifest: {requirement.name}"
            )
        for relative_file in files:
            source = Path(distribution.locate_file(relative_file))
            try:
                relative = source.resolve().relative_to(site_root)
            except ValueError:
                continue
            if relative.as_posix() in VENDOR_RUNTIME_SKIP_PATHS:
                continue
            if any(part == "__pycache__" for part in relative.parts) or source.name.endswith(
                (".pyc", ".pyo")
            ):
                continue
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            if source.is_file():
                shutil.copy2(source, destination, follow_symlinks=True)
        copied_distributions.append(
            f"{distribution.metadata['Name']}=={distribution.version}"
        )
    if not copied_distributions:
        raise BundleBuildError("offline runtime dependency set is empty")


def _manifest_files(runtime_root: Path) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for path in sorted((runtime_root / "payload").rglob("*")):
        if path.is_symlink():
            raise BundleBuildError(f"generated runtime contains a symlink: {path}")
        if not path.is_file():
            continue
        relative = path.relative_to(runtime_root).as_posix()
        entries.append(
            {
                "path": relative,
                "size": path.stat().st_size,
                "sha256": _sha256(path),
            }
        )
    return entries


def _remove_generated_bytecode(root: Path) -> None:
    for cache in sorted(root.rglob("__pycache__"), reverse=True):
        shutil.rmtree(cache)
    for generated in root.rglob("*.py[co]"):
        generated.unlink()


def build_runtime(
    plugin_root: Path,
    *,
    python_minors: tuple[str, ...],
    offline: bool,
) -> dict[str, object]:
    plugin_root = plugin_root.expanduser().resolve()
    manifest_path = plugin_root / ".codex-plugin" / "plugin.json"
    if not manifest_path.is_file():
        raise BundleBuildError(f"plugin manifest is missing: {manifest_path}")
    architecture_sha256 = _sha256(ARCHITECTURE_DOCUMENT)
    if architecture_sha256 != ARCHITECTURE_LOCK_SHA256:
        raise BundleBuildError(
            "locked architecture document changed; review and update the lock explicitly"
        )
    product_goal_sha256 = _sha256(PRODUCT_GOAL_DOCUMENT)
    if product_goal_sha256 != PRODUCT_GOAL_LOCK_SHA256:
        raise BundleBuildError(
            "locked product goal changed; review and update the lock explicitly"
        )
    _verify_governance_locks()
    system, machine, uv_platform = _platform_target()
    runtime_root = _reset_runtime_directory(plugin_root)
    payload_root = runtime_root / "payload"
    for source, relative in SOURCE_ITEMS:
        _copy_source(source, payload_root / relative)
    requirements = _export_requirements(payload_root)
    if len(python_minors) != 1:
        raise BundleBuildError("self-contained runtime requires exactly one Python minor")
    python_runtime = _copy_self_contained_python(payload_root, python_minors[0])
    python_abis = tuple(
        _build_vendor_tree(
            payload_root,
            requirements,
            minor,
            uv_platform,
            offline=offline,
        )
        for minor in python_minors
    )
    _scrub_embedded_build_paths(payload_root / "vendor")
    _remove_generated_bytecode(payload_root)
    files = _manifest_files(runtime_root)
    manifest: dict[str, object] = {
        "schema_version": "1.1.0",
        "runtime_version": _read_runtime_version(),
        "bundle_digest": _canonical_sha256(files),
        "source_architecture_sha256": architecture_sha256,
        "source_product_goal_sha256": product_goal_sha256,
        "entrypoint": "payload/runtime_launcher.py",
        "platform": {
            "system": system,
            "machine": machine,
            "python_abis": list(python_abis),
        },
        "python_runtime": python_runtime,
        "self_contained_runtime": True,
        "network_required_at_install": False,
        "mcp_used": False,
        "files": files,
    }
    (runtime_root / "runtime-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build the immutable offline runtime bundled with the host plugin."
    )
    parser.add_argument("--plugin-root", type=Path, default=DEFAULT_PLUGIN_ROOT)
    parser.add_argument(
        "--python-minors",
        default="3.12",
        help="Comma-separated Python minor versions to bundle.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Require every dependency artifact to exist in the local uv cache.",
    )
    return parser


def main() -> int:
    args = _parser().parse_args()
    python_minors = tuple(
        value.strip() for value in args.python_minors.split(",") if value.strip()
    )
    if not python_minors:
        raise SystemExit("at least one Python minor version is required")
    try:
        manifest = build_runtime(
            args.plugin_root,
            python_minors=python_minors,
            offline=args.offline,
        )
    except (BundleBuildError, OSError, subprocess.CalledProcessError) as error:
        print(json.dumps({"status": "error", "detail": str(error)}, indent=2))
        return 1
    print(
        json.dumps(
            {
                "status": "ok",
                "runtime_version": manifest["runtime_version"],
                "bundle_digest": manifest["bundle_digest"],
                "file_count": len(manifest["files"]),
                "plugin_root": str(args.plugin_root.expanduser().resolve()),
                "python_abis": manifest["platform"]["python_abis"],
                "mcp_used": False,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
