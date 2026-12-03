#!/usr/bin/env python3
"""Copy the simulator core, agents, bots and arenas into the webapp bundle.

Vercel uploads only the project root (webapp/), so the Python sources have to
live inside it. The originals remain the source of truth; run this after
changing them. SOURCES.sha256 records what was copied so drift is visible.
"""
from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

WEBAPP = Path(__file__).resolve().parents[1]
REPO = WEBAPP.parent
LAB = REPO / "DEADLOCK_ARENA_LAB" / "arena_lab"
LIB = WEBAPP / "api" / "_lib"
PUBLIC_ARENAS = WEBAPP / "public" / "arenas"

CORE = [
    (LAB / "engine.py", LIB / "engine.py"),
    (LAB / "runner.py", LIB / "runner.py"),
    (LAB / "sdk" / "agent_sdk.py", LIB / "sdk" / "agent_sdk.py"),
]


def copy(src: Path, dst: Path) -> None:
    if not src.is_file():
        raise SystemExit(f"missing source: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if not LAB.is_dir():
        raise SystemExit(f"arena lab not found: {LAB}")

    copied: list[Path] = []
    for src, dst in CORE:
        copy(src, dst)
        copied.append(dst)

    for src in sorted((REPO / "agent").glob("*.py")):
        dst = LIB / "agents" / src.name
        copy(src, dst)
        copied.append(dst)

    for src in sorted((LAB / "bots").glob("*.py")):
        dst = LIB / "bots" / src.name
        copy(src, dst)
        copied.append(dst)

    arena_files = sorted((LAB / "arenas").glob("*.json"))
    for src in arena_files:
        copy(src, LIB / "arenas" / src.name)
        copy(src, PUBLIC_ARENAS / src.name)

    manifest = LIB / "SOURCES.sha256"
    lines = [
        f"{sha256(path)}  {path.relative_to(LIB).as_posix()}"
        for path in copied
        if path.exists()
    ]
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"copied {len(copied)} python files and {len(arena_files)} arenas")
    print(f"manifest: {manifest.relative_to(WEBAPP)}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
