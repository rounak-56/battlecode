"""Resumable tournament checkpoints with atomic writes.

A checkpoint is the only thing that survives a Colab runtime preemption, so it has to be
safe against being read while half-written and against being resumed into a different
schedule. Two rules:

- Writes go to a temp file in the same directory, are flushed, then os.replace()d onto
  the target (atomic within a filesystem), and the previous good copy is kept as .bak.
- Resume compares a fingerprint (seed, repetitions, per-decision timeouts, agent labels,
  arena names). Match ids are only stable for the same schedule, so a mismatch is refused
  loudly rather than silently mixing two tournaments' results.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


class CheckpointMismatch(Exception):
    """Raised when a saved checkpoint does not belong to the requested schedule."""


def _atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    final = str(path)
    tmp = final + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"), ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())
    if os.path.exists(final):
        try:
            os.replace(final, final + ".bak")
        except OSError:
            pass
    os.replace(tmp, final)
    try:
        dir_fd = os.open(str(path.parent), os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except (OSError, AttributeError):
        pass


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class Checkpoint:
    """Incremental, reloadable progress record for one tournament job."""

    VERSION = 1

    def __init__(self, path, fingerprint: dict, job_id: str = ""):
        self.path = Path(path)
        self.fingerprint = fingerprint
        self.job_id = job_id
        self.rows = []                       # compact per-match rows (already reported)
        self.completed = set()               # match ids folded into rows
        self.failures = {}                   # match_id -> error text
        self.board_json = None
        self.field_json = None
        self.worker_seconds = 0.0
        self.started_at = time.time()

    # -------------------------------------------------------------- resume
    @classmethod
    def load(cls, path, fingerprint: dict, job_id: str = "", strict=True):
        cp = cls(path, fingerprint, job_id)
        data = _read_json(cp.path) or _read_json(Path(str(cp.path) + ".bak"))
        if not data:
            return cp
        if data.get("version") != cls.VERSION:
            if strict:
                raise CheckpointMismatch(f"checkpoint {cp.path.name} version {data.get('version')!r} != {cls.VERSION}")
            return cp
        saved = data.get("fingerprint") or {}
        if saved != fingerprint:
            if strict:
                diffs = [k for k in ("seed", "repetitions", "agents", "arenas", "timeout_ms", "startup_ms")
                         if saved.get(k) != fingerprint.get(k)]
                raise CheckpointMismatch(
                    f"checkpoint {cp.path.name} is a different schedule (differs in: {', '.join(diffs) or 'config'}); "
                    "start a fresh run or use the settings it was made with")
            return cp
        cp.rows = data.get("rows", [])
        cp.completed = set(data.get("completed", []))
        cp.failures = data.get("failures", {})
        cp.board_json = data.get("board")
        cp.field_json = data.get("field")
        cp.worker_seconds = float(data.get("worker_seconds", 0.0))
        cp.started_at = float(data.get("started_at", cp.started_at))
        return cp

    # -------------------------------------------------------------- record
    def already_done(self, match_id: str) -> bool:
        return match_id in self.completed

    def note_match(self, row, worker_seconds: float = 0.0):
        if row["id"] in self.completed:          # duplicate guard: never fold twice
            return False
        self.completed.add(row["id"])
        self.rows.append(row)
        self.worker_seconds += worker_seconds
        return True

    def note_failure(self, match_id: str, error: str):
        self.failures[match_id] = str(error)[:400]

    # -------------------------------------------------------------- persist
    def save(self, extra: dict | None = None):
        payload = {
            "version": self.VERSION, "job_id": self.job_id, "fingerprint": self.fingerprint,
            "updated_at": time.time(), "started_at": self.started_at,
            "completed": sorted(self.completed), "row_count": len(self.rows), "rows": self.rows,
            "failures": self.failures, "worker_seconds": round(self.worker_seconds, 3),
            "counts": {"completed": len(self.completed), "failed": len(self.failures)},
        }
        if self.board_json is not None:
            payload["board"] = self.board_json
        if self.field_json is not None:
            payload["field"] = self.field_json
        if extra:
            payload.update(extra)
        _atomic_write_json(self.path, payload)
        return payload

    def progress(self, total: int):
        done = len(self.completed)
        failed = len(self.failures)
        return {"total": total, "completed": done, "failed": failed,
                "remaining": max(0, total - done), "accounted": done + failed}
