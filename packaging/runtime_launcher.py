#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from pathlib import Path


PAYLOAD_ROOT = Path(__file__).resolve().parent
SOURCE_ROOT = PAYLOAD_ROOT / "src"


def _activate_source() -> None:
    sys.dont_write_bytecode = True
    abi = f"cp{sys.version_info.major}{sys.version_info.minor}"
    vendor = PAYLOAD_ROOT / "vendor" / abi
    if not vendor.is_dir():
        raise RuntimeError(f"bundled dependencies are missing for {abi}")
    vendor_path = str(vendor)
    if vendor_path not in sys.path:
        sys.path.insert(0, vendor_path)
    source = str(SOURCE_ROOT)
    if source not in sys.path:
        sys.path.insert(0, source)
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    os.environ.setdefault("PYTHONNOUSERSITE", "1")


def _self_check() -> dict[str, object]:
    _activate_source()
    import fastapi
    import httpx
    import pydantic
    import pytest
    import uvicorn
    import yaml

    from agent_platform import __version__
    from agent_platform.settings import PROJECT_ROOT

    return {
        "status": "ok",
        "runtime_version": __version__,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "machine": platform.machine().lower(),
        "self_contained": True,
        "project_root": str(PROJECT_ROOT),
        "dependencies": {
            "fastapi": fastapi.__version__,
            "httpx": httpx.__version__,
            "pydantic": pydantic.__version__,
            "pytest": pytest.__version__,
            "pyyaml": yaml.__version__,
            "uvicorn": uvicorn.__version__,
        },
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Isolated launcher for the bundled Enterprise Agent Team runtime."
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--self-check", action="store_true")
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.self_check:
        print(json.dumps(_self_check(), sort_keys=True))
        return 0

    _activate_source()
    import uvicorn

    uvicorn.run(
        "agent_platform.api:app",
        host=args.host,
        port=args.port,
        loop="asyncio",
        http="h11",
        access_log=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
