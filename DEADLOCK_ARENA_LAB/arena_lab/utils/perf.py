"""CPU accounting and O(1) incremental tournament statistics.

Two jobs:
1. Size the worker pool from the machine we actually got (containers and Colab cap CPU
   with cgroup quota, which os.cpu_count() ignores completely).
2. Replace the per-match full rescan of every result. analyze.leaderboard() walks all
   results and rebuilds every list from scratch, so calling it after each match is
   O(matches^2) over a run. The accumulators here fold each finished match in once.
"""
from __future__ import annotations

import os
from pathlib import Path

BOARD_FIELDS = ("place", "pts", "relay", "hp", "deaths", "alive", "avg_ms", "dmg")
MAX_WORKERS_LIMIT = 32


def visible_cpus() -> int:
    """CPU count the process is actually allowed to use."""
    n = 0
    try:
        n = len(os.sched_getaffinity(0))          # respects cpuset pinning
    except (AttributeError, OSError):
        n = 0
    if not n:
        n = os.cpu_count() or 1
    quota = cgroup_cpu_quota()
    if quota is not None:
        n = max(1, min(n, int(quota + 0.999)))    # fractional quota -> ceil
    return max(1, n)


def cgroup_cpu_quota():
    """v2 cpu.max then v1 cpu.cfs_quota/period. None when unlimited/absent."""
    try:
        raw = Path("/sys/fs/cgroup/cpu.max").read_text(encoding="utf-8").split()
        if raw and raw[0] != "max":
            return float(raw[0]) / float(raw[1])
    except (OSError, ValueError, IndexError, ZeroDivisionError):
        pass
    try:
        quota = float(Path("/sys/fs/cgroup/cpu/cpu.cfs_quota_us").read_text(encoding="utf-8"))
        period = float(Path("/sys/fs/cgroup/cpu/cpu.cfs_period_us").read_text(encoding="utf-8"))
        if quota > 0 and period > 0:
            return quota / period
    except (OSError, ValueError, ZeroDivisionError):
        pass
    return None


def default_workers() -> int:
    """Pool width for this machine.

    Every match already spawns 4 agent subprocesses, so one worker uses roughly 4
    interpreters. We deliberately do not oversubscribe: leave a slice for the parent
    (result folding, HTTP, checkpoint writes) once we are past two cores.
    """
    cpus = visible_cpus()
    if cpus <= 2:
        return max(1, cpus)
    return max(1, min(MAX_WORKERS_LIMIT, cpus - 1))


def memory_headroom_mb() -> int | None:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def suggest_workers(requested=None) -> tuple:
    """Resolve a requested width against reality. Returns (workers, note)."""
    auto = default_workers()
    if requested in (None, "", "auto", 0, "0"):
        head = memory_headroom_mb()
        note = f"auto: {visible_cpus()} usable CPU"
        if head is not None:
            note += f", {head} MiB available RAM"
            if head < 1500:
                low = max(1, head // 400)
                if low < auto:
                    note += f" -> capped to {low} (each worker holds ~4 agent processes)"
                    return low, note
        return auto, note
    try:
        want = max(1, min(MAX_WORKERS_LIMIT, int(requested)))
    except (TypeError, ValueError):
        return auto, f"invalid MAX_WORKERS {requested!r} -> {auto}"
    if want > visible_cpus() * 2:
        return want, f"{want} workers on {visible_cpus()} CPU: oversubscribed, expect slower per-match wall time"
    return want, f"{want} workers on {visible_cpus()} usable CPU"


def _mean(pairs):
    total = n = 0
    for value in pairs:
        if value is None:
            continue
        total += value
        n += 1
    return (total / n) if n else None


class LiveLeaderboard:
    """Additive per-agent standings. Rows match analyze.leaderboard() output exactly."""

    def __init__(self):
        self._a: dict = {}

    def _slot(self, label):
        s = self._a.get(label)
        if s is None:
            s = self._a[label] = {"matches": 0, "place": 0.0, "pts": 0.0, "relay": 0.0, "hp": 0.0,
                                  "deaths": 0.0, "alive": 0.0, "avg_ms": 0.0, "dmg": 0.0,
                                  "counts": dict.fromkeys(BOARD_FIELDS, 0),
                                  "wins": 0, "max_ms": None, "problems": 0}
        return s

    def add(self, result):
        for t in result["teams"]:
            s = self._slot(t["label"])
            s["matches"] += 1
            s["place"] += t["place"]
            s["counts"]["place"] += 1
            s["pts"] += t["tournament_points"]
            s["counts"]["pts"] += 1
            s["relay"] += t["relay_points"]
            s["counts"]["relay"] += 1
            s["hp"] += t["hp"]
            s["counts"]["hp"] += 1
            s["deaths"] += t["player_deaths"]
            s["counts"]["deaths"] += 1
            s["alive"] += 1 if t["alive"] else 0
            s["counts"]["alive"] += 1
            s["dmg"] += t["stats"].get("dmg_dealt", 0)
            s["counts"]["dmg"] += 1
            if t["avg_ms"] is not None:
                s["avg_ms"] += t["avg_ms"]
                s["counts"]["avg_ms"] += 1
            if t["max_ms"] is not None:
                s["max_ms"] = t["max_ms"] if s["max_ms"] is None else max(s["max_ms"], t["max_ms"])
            s["problems"] += len(t["problems"])
            if t["place"] <= 1:
                s["wins"] += 1

    def rows(self):
        out = []
        for label, s in self._a.items():
            n = s["matches"]
            if not n:
                continue
            out.append({
                "label": label, "matches": n,
                "avg_place": s["place"] / s["counts"]["place"] if s["counts"]["place"] else None,
                "avg_points": s["pts"] / s["counts"]["pts"] if s["counts"]["pts"] else None,
                "wins": s["wins"] / n,
                "avg_relay": s["relay"] / s["counts"]["relay"] if s["counts"]["relay"] else None,
                "avg_hp": s["hp"] / s["counts"]["hp"] if s["counts"]["hp"] else None,
                "avg_deaths": s["deaths"] / s["counts"]["deaths"] if s["counts"]["deaths"] else None,
                "survive": s["alive"] / s["counts"]["alive"] if s["counts"]["alive"] else None,
                "avg_ms": s["avg_ms"] / s["counts"]["avg_ms"] if s["counts"]["avg_ms"] else None,
                "max_ms": s["max_ms"], "problems": s["problems"],
            })
        return sorted(out, key=lambda r: -(r["avg_points"] or 0))

    def to_json(self):
        return {"agents": self._a}

    @classmethod
    def from_json(cls, data):
        live = cls()
        for label, s in (data or {}).get("agents", {}).items():
            slot = live._slot(label)
            slot.update(s)
            slot.setdefault("counts", dict.fromkeys(BOARD_FIELDS, 0))
        return live


class LiveField:
    """Additive hero-vs-field averages for the FIELD_KEYS comparison table."""

    def __init__(self, keys):
        self.keys = list(keys)
        self._sum = {k: [0.0, 0] for k in self.keys}          # hero
        self._field = {k: [0.0, 0] for k in self.keys}

    def add(self, result):
        hero_seat = result["hero_seat"]
        for t in result["teams"]:
            tgt = self._sum if t["seat"] == hero_seat else self._field
            for k in self.keys:
                v = (t["relay_points"] if k == "relay_points" else
                     t["player_deaths"] if k == "player_deaths" else t["stats"].get(k, 0))
                acc = tgt[k]
                acc[0] += v
                acc[1] += 1

    def rows(self):
        return {k: ((self._sum[k][0] / self._sum[k][1]) if self._sum[k][1] else None,
                    (self._field[k][0] / self._field[k][1]) if self._field[k][1] else None)
                for k in self.keys}

    def to_json(self):
        return {"keys": self.keys, "hero": self._sum, "field": self._field}

    @classmethod
    def from_json(cls, data):
        live = cls((data or {}).get("keys", []))
        live._sum = {k: list(v) for k, v in (data or {}).get("hero", {}).items()}
        live._field = {k: list(v) for k, v in (data or {}).get("field", {}).items()}
        return live
