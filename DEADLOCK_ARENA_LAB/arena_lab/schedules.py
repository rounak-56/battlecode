"""Match schedule builders: two ways to turn a set of agents and arenas into match specs.

Both return ``(specs, arena_batches)``. ``specs`` is the flat work list the process pool consumes
and ``arena_batches`` groups the same dicts per arena so the dashboard can show one card per arena.

Match ids are deterministic for a given (agents, arenas, seed, repetitions/matches). That is what
makes checkpoint resume possible: a restarted run regenerates the same ids and skips the ones already
folded in. Ids keep an ``aNN_`` prefix because ``pool_worker.arena_index_of`` and the per-arena
leaderboard parse it.

Every spec must carry the full field set below -- ``runner.play_match`` reads the core keys and
``server._ingest`` / ``finalize`` read the bookkeeping ones.
"""
from __future__ import annotations

import itertools
import random
from pathlib import Path

SPEC_KEYS = ("arena", "agents", "seed", "match_id", "timeout_ms", "startup_ms", "log_dir",
             "hero_seat", "arena_index", "global_index", "repetition")


def _spec(arena, seats, seed, match_id, timeout_ms, startup_ms, log_dir, hero_seat,
          arena_index, global_index, repetition):
    return {"arena": arena, "agents": seats, "seed": seed, "match_id": match_id,
            "timeout_ms": timeout_ms, "startup_ms": startup_ms, "log_dir": str(log_dir),
            "hero_seat": hero_seat, "arena_index": arena_index, "global_index": global_index,
            "repetition": repetition}


def build_exhaustive_specs(agents, arenas, seed, out, timeout_ms, startup_ms, repetitions=1):
    """Every unique four-agent combination once per arena, in arena-major order."""
    if len(agents) < 4:
        raise ValueError("Exhaustive four-agent mode requires at least 4 valid selected agents")
    rng = random.Random(seed)
    combinations = list(itertools.combinations(range(len(agents)), 4))
    specs, global_index = [], 0
    arena_batches = [[] for _ in arenas]
    for arena_index, arena in enumerate(arenas):
        ordered = list(combinations)
        rng.shuffle(ordered)
        for combo_index, combo in enumerate(ordered):
            # Randomize the base seat order, then rotate it deterministically so
            # seat assignment is not permanently tied to the combination order.
            seats_ix = list(combo)
            rng.shuffle(seats_ix)
            shift = combo_index % 4
            seats_ix = seats_ix[shift:] + seats_ix[:shift]
            seats = [agents[ix] for ix in seats_ix]
            for rep in range(max(1, int(repetitions))):
                match_id = (f"a{arena_index:02d}_m{combo_index:04d}"
                            if rep == 0 and int(repetitions) == 1
                            else f"a{arena_index:02d}_r{rep}_m{combo_index:04d}")
                spec = _spec(arena, seats, seed * 1000000 + global_index, match_id, timeout_ms, startup_ms,
                             Path(out) / "logs", 0, arena_index, global_index, rep)
                arena_batches[arena_index].append(spec)
                specs.append(spec)
                global_index += 1
    return specs, arena_batches


def pad_opponents(others, fill, wanted=3):
    """Return (opponent list, fill label) with at least ``wanted`` rivals, padded with the fill bot.

    Padding is labelled ``starter``, ``starter#2``, ... so the leaderboard (which groups by label)
    keeps the copies as separate seats instead of merging them into one row.
    """
    from runner import resolve_agent

    fill_path, fill_label = fill if isinstance(fill, tuple) else resolve_agent(fill)
    padded = list(others)
    while len(padded) < wanted:
        n = sum(1 for a in padded if a[1].split("#")[0] == fill_label) + 1
        padded.append((fill_path, fill_label if n == 1 else f"{fill_label}#{n}"))
    return padded, fill_label


def build_hero_specs(agents, arenas, hero_index, fill, seed, out, timeout_ms, startup_ms,
                     matches, repetitions=1):
    """The hero plays in every match; the other three seats are rotating rivals.

    Cheaper than exhaustive by design: you pick how many matches to pay for, and none of them are
    wasted on combinations that exclude the agent you are trying to improve. The hero occupies each
    of the four spawn corners in turn (seats cycle every 4 matches) and the arena changes on the
    same 4-match boundary, so every hero seat is sampled on every arena.
    """
    if len(agents) < 2:
        raise ValueError("Hero mode needs at least 2 selected agents: the hero and one rival")
    if not arenas:
        raise ValueError("no arenas to schedule")
    hero_index %= len(agents)
    hero = agents[hero_index]
    rivals = [a for i, a in enumerate(agents) if i != hero_index]
    rivals, _ = pad_opponents(rivals, fill)

    rounds = max(1, int(round(int(matches) / 4)))
    specs, global_index = [], 0
    arena_batches = [[] for _ in arenas]
    for rep in range(max(1, int(repetitions))):
        for round_index in range(rounds):
            arena_index = round_index % len(arenas)
            arena = arenas[arena_index]
            rng = random.Random(seed * 7919 + round_index + rep * 1000003)
            pool = list(rivals)
            # With more than 3 rivals, sample a fresh trio each round; with exactly 3, rotate the
            # order so the trio still meets the hero from different seat alignments.
            opponents = rng.sample(pool, 3) if len(pool) > 3 else (pool[round_index % 3:] + pool[:round_index % 3])
            for hero_seat in range(4):
                seats, cursor = [], iter(opponents)
                for seat in range(4):
                    seats.append(hero if seat == hero_seat else next(cursor))
                match_id = (f"a{arena_index:02d}_h{hero_seat}_m{round_index:04d}"
                            if rep == 0 and int(repetitions) == 1
                            else f"a{arena_index:02d}_r{rep}_h{hero_seat}_m{round_index:04d}")
                spec = _spec(arena, seats, seed * 1000000 + global_index, match_id, timeout_ms, startup_ms,
                             Path(out) / "logs", hero_seat, arena_index, global_index, rep)
                arena_batches[arena_index].append(spec)
                specs.append(spec)
                global_index += 1
    return specs, arena_batches
