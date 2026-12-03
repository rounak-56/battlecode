"""Tournament runtime configuration.

Precedence for every knob: explicit request body > environment variable > default.
Environment variables exist so a Colab cell can set them once and have the dashboard
and the CLI agree, without editing source.
"""
from __future__ import annotations

import os

SAVE_REPLAY_MODES = ("all", "failed", "selected", "none")
SCHEDULE_MODES = ("exhaustive", "hero")

#: Upper bound on pool width. Beyond this, per-worker RSS and agent subprocess
#: fan-out (4 interpreters per worker) dominate any throughput gain.
MAX_WORKERS_LIMIT = 32

#: Ceiling on one run's match count, mirrored from server.MAX_MATCHES so a hero-mode request can be
#: clamped here instead of rejected after the schedule has already been built.
MAX_MATCHES_LIMIT = 25000

ENV_PREFIX = "DEADLOCK_"


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(ENV_PREFIX + name, "")
    try:
        return int(raw) if raw.strip() else default
    except (ValueError, AttributeError):
        return default


def _env_str(name: str, default: str) -> str:
    raw = os.environ.get(ENV_PREFIX + name)
    return raw.strip() if raw and raw.strip() else default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(ENV_PREFIX + name, "")
    if not raw.strip():
        return default
    return raw.strip().lower() in ("1", "true", "yes", "y", "on")


def _clamp(value, lo: int, hi: int, default: int) -> int:
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, value))


class RunConfig:
    """Resolved settings for one tournament run."""

    def __init__(self, body=None):
        body = body or {}
        from utils.perf import default_workers

        def pick(key, env_name, default):
            if key in body and body[key] not in (None, ""):
                return body[key]
            return _env_str(env_name, str(default))

        # MAX_WORKERS: 0 or "auto" means size from the machine we actually landed on.
        raw_workers = pick("max_workers", "MAX_WORKERS", "auto")
        if str(raw_workers).strip().lower() in ("auto", "0", ""):
            self.max_workers = default_workers()
        else:
            self.max_workers = _clamp(raw_workers, 1, MAX_WORKERS_LIMIT, default_workers())

        self.batch_size = _clamp(pick("batch_size", "BATCH_SIZE", 200), 1, 5000, 200)
        self.checkpoint_interval = _clamp(pick("checkpoint_interval", "CHECKPOINT_INTERVAL", 250), 0, 1_000_000, 250)
        self.seed = _clamp(pick("seed", "RANDOM_SEED", 1), 1, 2_000_000_000, 1)
        self.repetitions = _clamp(pick("repetitions", "REPETITIONS", 1), 1, 100, 1)
        self.auto_resume = _env_bool("AUTO_RESUME", str(body.get("auto_resume", True)).lower() != "false")
        self.timeout_ms = _clamp(pick("timeout_ms", "TIMEOUT_MS", 1000), 10, 10000, 1000)
        self.startup_ms = _clamp(pick("startup_ms", "STARTUP_MS", 20000), 1000, 60000, 20000)

        mode = str(pick("save_replays", "SAVE_REPLAYS", "failed")).lower().strip()
        if mode == "bad":            # CLI vocabulary used by lab.py
            mode = "failed"
        self.save_replays = mode if mode in SAVE_REPLAY_MODES else "failed"
        self.selected_replay_ids = [str(m) for m in (body.get("replay_ids") or [])][:2000]

        # Schedule shape. "hero" keeps the hero in every match and caps the run at `matches`,
        # which is the difference between 15,730 matches and the few hundred you actually need.
        sched = str(pick("mode", "MODE", "exhaustive")).lower().strip()
        if sched in ("hero-only", "heroonly", "hero_only", "quick"):
            sched = "hero"
        self.mode = sched if sched in SCHEDULE_MODES else "exhaustive"
        self.matches = _clamp(pick("matches", "MATCHES", 200), 4, MAX_MATCHES_LIMIT, 200)
        self.hero = str(pick("hero", "HERO", "")).strip()
        self.fill = str(pick("fill", "FILL", "starter")).strip() or "starter"

    @property
    def hero_matches(self):
        """Match count rounded up to a whole number of 4-match rounds, so the hero gets every seat."""
        return max(4, ((self.matches + 3) // 4) * 4)

    def as_dict(self):
        return {
            "max_workers": self.max_workers, "batch_size": self.batch_size,
            "checkpoint_interval": self.checkpoint_interval, "seed": self.seed,
            "repetitions": self.repetitions, "save_replays": self.save_replays,
            "auto_resume": self.auto_resume, "timeout_ms": self.timeout_ms,
            "startup_ms": self.startup_ms, "mode": self.mode,
            "matches": self.hero_matches, "hero": self.hero, "fill": self.fill,
        }

    def fingerprint(self, agent_labels, arena_names):
        """Identity of a schedule. Resume refuses to merge different fingerprints."""
        return {
            "seed": self.seed, "repetitions": self.repetitions,
            "timeout_ms": self.timeout_ms, "startup_ms": self.startup_ms,
            "mode": self.mode, "matches": self.hero_matches, "hero": self.hero,
            "agents": list(agent_labels), "arenas": list(arena_names),
        }
