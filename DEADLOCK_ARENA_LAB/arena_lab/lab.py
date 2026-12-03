#!/usr/bin/env python3
"""DEADLOCK '26 arena lab: run many agents on many arenas and find where YOUR agent is weak.

  python3 lab.py run --arena arenas/hollow_manor_default.json --agents my_agent.py starter rusher turtle --matches 16
  python3 lab.py gen-arena --seed 7 --out arenas/mine.json
  python3 lab.py check-arena arenas/mine.json
  python3 lab.py repro results/<run>/repro --agent my_agent.py
  python3 lab.py serve        # web page: upload agents + animated replays
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze import TAG_HELP, ascii_board, f, write_reports  # noqa: E402
from arenagen import generate  # noqa: E402
from engine import Arena, ArenaError  # noqa: E402
from inprocess import play_match as play_match_inprocess  # noqa: E402
from runner import AgentProc, BUILTIN, play_match as play_match_subprocess, resolve_agent  # noqa: E402
from schedules import build_exhaustive_specs, build_hero_specs  # noqa: E402


def load_arenas(paths):
    arenas = []
    for p in paths:
        pp = Path(p)
        files = sorted(pp.glob("*.json")) if pp.is_dir() else [pp]
        for fp in files:
            data = json.loads(fp.read_text(encoding="utf-8"))
            data.setdefault("name", fp.stem)
            Arena(data, source=str(fp))  # validate early with a readable error
            arenas.append(data)
    if not arenas:
        raise SystemExit("no arena JSON files found")
    return arenas


def _dedupe_labels(agents):
    """Two files named agent.py get distinct leaderboard rows: the second becomes ``agent#2``."""
    seen, labels = {}, []
    for _path, label in agents:
        seen[label] = seen.get(label, 0) + 1
        labels.append(label if seen[label] == 1 else f"{label}#{seen[label]}")
    return [(path, label) for (path, _), label in zip(agents, labels)]


def build_specs(args, arenas):
    """Build the schedule. ``--mode hero`` (default) seats the hero in every match; ``--mode
    exhaustive`` plays every unique 4-agent combination, which buys far more matches per arena.
    Both share schedules.py with the HTTP server, so an id means the same thing in either flow."""
    agents = _dedupe_labels([resolve_agent(a) for a in args.agents])
    if args.mode == "exhaustive":
        specs, _ = build_exhaustive_specs(agents, arenas, args.seed, args.out, args.timeout_ms,
                                         args.startup_ms)
        return specs, "exhaustive 4-agent combinations"
    if len(agents) < 2:
        raise SystemExit("hero mode needs at least 2 agents: the hero and one rival")
    specs, _ = build_hero_specs(agents, arenas, args.hero, args.fill, args.seed, args.out,
                                args.timeout_ms, args.startup_ms, args.matches)
    return specs, agents[args.hero % len(agents)][1]


def cmd_run(args):
    arenas = load_arenas(args.arena)
    out = Path(args.out or f"results/{time.strftime('%Y%m%d-%H%M%S')}")
    args.out = str(out)
    out.mkdir(parents=True, exist_ok=True)
    if args.jobs is None:      # a subprocess match wants 4 interpreters, an in-process match wants 1
        args.jobs = os.cpu_count() if args.engine == "inprocess" else max(1, min(4, (os.cpu_count() or 2) // 2))
    try:
        specs, hero_label = build_specs(args, arenas)
    except ValueError as exc:          # schedule prerequisites: say it plainly, no traceback
        raise SystemExit(str(exc))
    run_one = play_match_inprocess if args.engine == "inprocess" else play_match_subprocess
    if args.engine == "inprocess":      # a colliding seat pair would only surface as a failed match
        collide = [s["match_id"] for s in specs if len({a[0] for a in s["agents"]}) != len(s["agents"])]
        if collide:
            raise SystemExit(f"in-process mode needs a distinct agent file per seat ({collide[0]} reuses one); "
                             "drop one copy or use --engine subprocess")
    limit = f"timeout={args.timeout_ms} ms" if args.engine == "subprocess" else "timeout NOT enforced"
    print(f"hero = {hero_label} | {len(specs)} matches | {len(arenas)} arena(s) | engine={args.engine} | "
          f"jobs={args.jobs} | {limit}\n")
    results, t0 = [], time.time()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futs = {pool.submit(run_one, s): s for s in specs}
        for n, fut in enumerate(as_completed(futs), 1):
            s = futs[fut]
            try:
                r = fut.result()
            except Exception as exc:  # engine/harness bug or arena problem: show it, keep going
                print(f"[{n}/{len(specs)}] {s['match_id']} FAILED to run: {type(exc).__name__}: {exc}")
                continue
            results.append(r)
            h = r["teams"][r["hero_seat"]]
            print(f"[{n}/{len(specs)}] {r['match_id']} {r['arena'][:18]:<18} seat {r['hero_seat']} -> hero place {h['place']} (relay {h['relay_points']}, hp {h['hp']}, "
                  f"{'alive' if h['alive'] else 'ELIMINATED t' + str(h['elim_tick'])}) | " + " ".join(f"{t['label']}:{t['place']}" for t in r["teams"] if t["seat"] != r["hero_seat"]))
    if not results:
        raise SystemExit("no match completed")
    rep = write_reports(results, out, hero_label, bad_place=args.bad_place, save_replays=args.save_replays)
    print(f"\n{len(results)} matches in {time.time() - t0:.0f}s\n")
    print(f"{'agent':<14}{'matches':>8}{'avg place':>11}{'avg pts':>9}{'win%':>6}{'relay':>7}{'deaths':>8}{'ms avg/max':>13}{'faults':>8}")
    for b in rep["board"]:
        print(f"{b['label']:<14}{b['matches']:>8}{f(b['avg_place']):>11}{f(b['avg_points']):>9}{b['wins'] * 100:>6.0f}{f(b['avg_relay'], 1):>7}{f(b['avg_deaths']):>8}"
              f"{f(b['avg_ms'], 1) + '/' + f(b['max_ms'], 0):>13}{b['problems']:>8}" + ("  <- hero" if b["label"] == hero_label else ""))
    print("\nWHERE THE HERO IS WEAK (fix top rows first):")
    for t in [t for t in rep["tags"] if t["impact"] > 0][:8]:
        print(f"  {t['tag']:<20} {t['matches']:>3} matches ({t['share'] * 100:>3.0f}%)  avg place {f(t['avg_place_with'])} vs {f(t['avg_place_without'])} without   {TAG_HELP[t['tag']]}")
    if not rep["tags"]:
        print("  nothing flagged")
    print(f"\n{len(rep['bad'])} bad match(es). Worst:")
    for b in sorted(rep["bad"], key=lambda b: (-b["place"], b["relay_points"]))[:5]:
        print(f"  {b['match']} place {b['place']} seat {b['seat']} on {b['arena']}: " + ", ".join(sorted({t[0] for t in b['tags']})))
    print(f"\nreport : {out / 'summary.md'}\nviewer : open ../viewer/index.html and load {out / 'replays'}/<match>.json\nreplay your fixes on the failing situations:  python3 lab.py repro {out / 'repro'} --agent <your agent>")


def cmd_gen(args):
    data = generate(seed=args.seed, walls=args.walls, name=args.name)
    Path(args.out).write_text(json.dumps(data, indent=1), encoding="utf-8")
    print("\n".join(Arena(data).to_grid()))
    print(f"\nwrote {args.out}")


def cmd_check(args):
    for p in args.files:
        try:
            a = Arena.load(p)
        except (ArenaError, KeyError, ValueError) as exc:
            print(f"INVALID {p}: {exc}")
            continue
        print(f"OK {p}  ({a.name}: {len(a.walls)} walls, {len(a.relays)} relays, {len(a.wells)} wells)")
        print("\n".join(a.to_grid()))


def _acts(msg):
    if not msg:
        return "(none)"
    return ", ".join(f"{a['unit_id']}:{a['action']}" + (f" {a.get('direction')}{a.get('steps')}" if a["action"] == "MOVE" else "") +
                     (f"->{a.get('target_unit_id')}" if a["action"] == "ATTACK" else "") + (f" r{a.get('relay_id')}" if a["action"] == "CAPTURE" else "")
                     for a in msg.get("actions", [])) or "WAIT"


def cmd_repro(args):
    files = []
    for item in args.path:
        target = Path(item)
        files += sorted(target.glob("*.json")) if target.is_dir() else [target]
    path, label = resolve_agent(args.agent)
    changed = same = 0
    for fp in files:
        doc = json.loads(fp.read_text(encoding="utf-8"))
        proc = AgentProc(path, Path("repro_agent.log"))
        proc.send({"match_id": doc["frames"][0]["match_id"], "tick": 0, "observation": {"warmup": True}})
        proc.recv(doc["frames"][0]["match_id"], 0, time.monotonic() + 5)
        print(f"\n=== {fp.name}: {doc['note']}")
        last_now = None
        for fr in doc["frames"]:
            proc.send(fr)
            msg, why = proc.recv(fr["match_id"], fr["tick"], time.monotonic() + args.timeout_ms / 1000)
            rec = doc["recorded_replies"].get(str(fr["tick"]))
            now, then = _acts(msg), _acts(rec)
            flag = "same   " if now == then else "CHANGED"
            changed += flag == "CHANGED"
            same += flag == "same   "
            print(f"  t{fr['tick']:03d} {flag} now: {now}" + ("" if now == then else f"   | was: {then}") + (f"  [{why}]" if why else ""))
            last_now = fr
        proc.close()
        if args.board and last_now:
            print(ascii_board(last_now["observation"], last_now["observation"]["team"]["id"]))
    print(f"\n{label}: {changed} decision(s) changed, {same} unchanged across {len(files)} situation(s)")


def cmd_serve(args):
    from server import serve
    serve(args.host, args.port, open_browser=not args.no_browser)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="play many matches and analyse the hero")
    r.add_argument("--arena", nargs="+", default=["arenas"], help="arena JSON file(s) or folder(s); matches cycle through them")
    r.add_argument("--agents", nargs="+", required=True, help=f".py file / executable, or built-in ({', '.join(BUILTIN)}); first one is the hero")
    r.add_argument("--hero", type=int, default=0, help="index in --agents of the agent to analyse")
    r.add_argument("--mode", choices=["hero", "exhaustive"], default="hero",
                   help="hero: the hero plays every match (fast). exhaustive: every unique 4-agent combination (slow, complete)")
    r.add_argument("--fill", default="starter", help="bot used when fewer than 4 agents are given")
    r.add_argument("--engine", choices=["subprocess", "inprocess"], default="subprocess",
                   help="subprocess: real agent programs over NDJSON, timeouts enforced (faithful). "
                        "inprocess: decide() called in the worker, ~1.6x throughput at full cores, "
                        "no timeout or kill - for agents you trust")
    r.add_argument("--matches", type=int, default=16, help="multiple of 4 recommended: hero rotates through every spawn corner")
    r.add_argument("--jobs", type=int, default=None,
                   help="parallel matches (default: half your cores capped at 4 for subprocess, all cores for inprocess)")
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--timeout-ms", type=int, default=1000)
    r.add_argument("--startup-ms", type=int, default=5000)
    r.add_argument("--bad-place", type=int, default=3, help="hero placement counted as a bad match (default 3 = 3rd or worse)")
    r.add_argument("--save-replays", choices=["bad", "all", "none"], default="bad")
    r.add_argument("--out", help="output folder (default results/<timestamp>)")
    r.set_defaults(fn=cmd_run)
    g = sub.add_parser("gen-arena", help="write a random 4-fold symmetric arena JSON")
    g.add_argument("--seed", type=int, default=1)
    g.add_argument("--walls", type=int, default=16, help="wall cells per quadrant")
    g.add_argument("--name")
    g.add_argument("--out", required=True)
    g.set_defaults(fn=cmd_gen)
    c = sub.add_parser("check-arena", help="validate arena JSON files and print them")
    c.add_argument("files", nargs="+")
    c.set_defaults(fn=cmd_check)
    p = sub.add_parser("repro", help="feed recorded failing situations to an agent and show if its decisions changed")
    p.add_argument("path", nargs="+", help="repro .json file(s) or a results/<run>/repro folder")
    p.add_argument("--agent", required=True)
    p.add_argument("--timeout-ms", type=int, default=2000)
    p.add_argument("--board", action="store_true", help="print an ASCII board of the last frame")
    p.set_defaults(fn=cmd_repro)
    s = sub.add_parser("serve", help="web UI: upload agents, run matches, watch animated replays")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(fn=cmd_serve)
    args = ap.parse_args()
    try:
        args.fn(args)
    except (ArenaError, FileNotFoundError) as exc:
        raise SystemExit(f"error: {exc}")


if __name__ == "__main__":
    main()
