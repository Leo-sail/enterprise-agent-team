#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_ROOT = Path(__file__).resolve().parent
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))

from host_distribution import (
    DEFAULT_ADAPTER_CONFIG,
    HOST_NAMES,
    PROJECT_ROOT,
    HostDistributionError,
    build_host_package,
    detect_hosts,
    install_host_package,
    load_adapter_config,
    uninstall_host_package,
    verify_host_package,
    verify_installed_host,
)


def _print(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def _host_values(value: str, config: dict[str, object]) -> list[str]:
    if value == "all":
        return list(HOST_NAMES)
    if value == "auto":
        detected = detect_hosts(config)
        if not detected:
            raise HostDistributionError(
                "no supported host CLI was detected; pass --host claude or --host codex"
            )
        return detected
    if value not in HOST_NAMES:
        raise HostDistributionError(f"unsupported host: {value}")
    return [value]


def _add_host(parser: argparse.ArgumentParser, *, allow_all: bool = True) -> None:
    choices = [*HOST_NAMES, "auto"]
    if allow_all:
        choices.append("all")
    parser.add_argument("--host", required=True, choices=choices)


def _add_install_paths(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--state-root", type=Path)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build and manage native Claude Code and Codex Skill packages."
    )
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--adapter-config", type=Path, default=DEFAULT_ADAPTER_CONFIG)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("adapters", help="Show the controlled host adapter registry.")

    build = subparsers.add_parser("build", help="Build deterministic host packages.")
    _add_host(build)
    build.add_argument("--output", type=Path, required=True)

    install = subparsers.add_parser("install", help="Install native host Skills.")
    _add_host(install)
    _add_install_paths(install)

    verify = subparsers.add_parser("verify", help="Verify installed native host Skills.")
    _add_host(verify)
    _add_install_paths(verify)

    package = subparsers.add_parser("verify-package", help="Verify a built package.")
    package.add_argument("path", type=Path)
    package.add_argument("--host", choices=HOST_NAMES)

    uninstall = subparsers.add_parser(
        "uninstall", help="Preview or apply native host Skill removal."
    )
    _add_host(uninstall)
    _add_install_paths(uninstall)
    uninstall.add_argument("--apply", action="store_true")
    return parser


def main() -> int:
    args = _parser().parse_args()
    try:
        config = load_adapter_config(args.adapter_config)
        if args.command == "adapters":
            _print(config)
            return 0
        if args.command == "verify-package":
            _print(verify_host_package(args.path, expected_host=args.host))
            return 0
        hosts = _host_values(args.host, config)
        results: list[dict[str, object]] = []
        for host_name in hosts:
            if args.command == "build":
                package_root = args.output / host_name / str(config["package_name"])
                manifest = build_host_package(
                    host_name,
                    package_root,
                    project_root=args.project_root,
                    adapter_config=args.adapter_config,
                )
                results.append(
                    {
                        "status": "built",
                        "host": host_name,
                        "package_path": str(package_root.resolve()),
                        "package_digest": manifest["package_digest"],
                        "runtime_version": manifest["runtime_version"],
                        "mcp_used": False,
                    }
                )
            elif args.command == "install":
                results.append(
                    install_host_package(
                        host_name,
                        home=args.home,
                        state_root=args.state_root,
                        project_root=args.project_root,
                        adapter_config=args.adapter_config,
                    )
                )
            elif args.command == "verify":
                results.append(
                    verify_installed_host(
                        host_name,
                        home=args.home,
                        state_root=args.state_root,
                        adapter_config=args.adapter_config,
                    )
                )
            elif args.command == "uninstall":
                results.append(
                    uninstall_host_package(
                        host_name,
                        home=args.home,
                        state_root=args.state_root,
                        adapter_config=args.adapter_config,
                        apply=args.apply,
                    )
                )
        _print({"results": results})
        return 0
    except (HostDistributionError, OSError) as error:
        _print({"status": "error", "detail": str(error)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
