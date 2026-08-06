#!/usr/bin/env python3
"""Check or refresh the repo-marketplace copy of the canonical plugin."""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "webnovel-writer"
DESTINATION = ROOT / "plugins" / "webnovel-writer"
IGNORED_DIRS = {"__pycache__", ".pytest_cache"}
IGNORED_SUFFIXES = {".pyc", ".pyo"}
IGNORED_FILES = {".DS_Store"}


def _ignored(path: Path) -> bool:
    return (
        any(part in IGNORED_DIRS for part in path.parts)
        or path.name in IGNORED_FILES
        or path.suffix in IGNORED_SUFFIXES
    )


def _manifest(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    if not root.is_dir():
        return result
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if _ignored(relative) or not path.is_file():
            continue
        result[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def check() -> int:
    source_manifest = _manifest(SOURCE)
    destination_manifest = _manifest(DESTINATION)
    if source_manifest == destination_manifest:
        print(f"Marketplace mirror is in sync ({len(source_manifest)} files).")
        return 0

    source_paths = set(source_manifest)
    destination_paths = set(destination_manifest)
    missing = sorted(source_paths - destination_paths)
    extra = sorted(destination_paths - source_paths)
    changed = sorted(
        path
        for path in source_paths & destination_paths
        if source_manifest[path] != destination_manifest[path]
    )
    for label, paths in (("missing", missing), ("extra", extra), ("changed", changed)):
        for path in paths[:20]:
            print(f"{label}: {path}", file=sys.stderr)
        if len(paths) > 20:
            print(f"{label}: ... and {len(paths) - 20} more", file=sys.stderr)
    return 1


def sync() -> int:
    if not SOURCE.is_dir():
        print(f"Canonical plugin missing: {SOURCE}", file=sys.stderr)
        return 2
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    staging = DESTINATION.parent / f".{DESTINATION.name}.syncing-{os.getpid()}"
    previous = DESTINATION.parent / f".{DESTINATION.name}.previous-{os.getpid()}"
    if staging.exists() or previous.exists():
        print("Stale sync directory exists; inspect it before retrying.", file=sys.stderr)
        return 2
    shutil.copytree(
        SOURCE,
        staging,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc", "*.pyo", ".DS_Store"),
    )
    try:
        if DESTINATION.exists():
            DESTINATION.rename(previous)
        staging.rename(DESTINATION)
        if previous.exists():
            shutil.rmtree(previous)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if previous.exists() and not DESTINATION.exists():
            previous.rename(DESTINATION)
        raise
    return check()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="只检查发布镜像是否与规范插件一致")
    group.add_argument("--sync", action="store_true", help="从规范插件刷新发布镜像")
    args = parser.parse_args()
    return check() if args.check else sync()


if __name__ == "__main__":
    raise SystemExit(main())
