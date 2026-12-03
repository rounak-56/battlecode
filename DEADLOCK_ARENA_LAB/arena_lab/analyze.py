"""Turns raw match results into 'where is my agent bad' answers."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

CRITICAL = {"PROTOCOL_OR_TIMEOUT", "STARTUP_FAILED"}
TAG_HELP = {
    "PROTOCOL_OR_TIMEOUT": "reply late/invalid/crash (real match would be VOID)",
    "STARTUP_FAILED": "no READY within startup deadline",
    "HERO_ELIMINATED": "whole team died (no revival left)",
    "DIED_TO_PULSE": "unit died while standing in an announced PULSE area",
    "DIED_OUTSIDE_ZONE": "unit died outside the shrinking safe zone",
    "KILLED_BY_HUNTER": "Warden Hunter took part in a kill",
    "OUTNUMBERED": "killed with 2+ enemies adjacent / 2+ attackers",
    "LOST_DUEL": "killed in a 1-on-1 melee",
    "DIED_LOW_FLUX": "died with < 2 Flux (could not attack or defend)",
    "DIED_SPLIT": "unit died > 8 tiles away from its ally",
    "LATE_FIRST_CAPTURE": "no relay captured by tick 40",
    "NO_RELAY_POINTS": "finished with 0 relay points",
    "RELAYS_LOST": "enemies flipped 3+ of your relays",
    "RELAY_CONTESTED": "your relays were contested > 40% of owned ticks",
    "PASSIVE": "both units WAIT on > 35% of ticks",
    "FLUX_STARVED": "Flux < 2 on > 40% of ticks",
    "FLUX_WASTED": "12+ Flux lost to the cap (hoarding at 14)",
    "INVALID_ACTIONS": "5+ actions turned into WAIT (illegal/unaffordable)",
    "BLOCKED_MOVES": "15+ legal MOVEs failed in resolution",
    "OSCILLATING": "a unit bounced between two tiles 8+ times",
    "PULSE_DAMAGE": "took PULSE damage 2+ times (avoidable: always announced)",
    "ZONE_DAMAGE": "took safe-zone damage 2+ times",
}


def _hero_team(res):
    return res["teams"][res["hero_seat"]]


def _oscillation(res):
    seat = res["hero_seat"]
    seqs = defaultdict(list)
    for t in sorted(res["trace"]):
        for u in res["trace"][t].get(seat, {}).get("units", []):
            seqs[u["id"]].append((t, tuple(u.get("end_pos", u["pos"]))))
    worst = None
    for uid, seq in seqs.items():
        count, start = 0, None
        for i in range(3, len(seq)):
            if seq[i][1] == seq[i - 2][1] and seq[i - 1][1] == seq[i - 3][1] and seq[i][1] != seq[i - 1][1]:
                count += 1
                start = start or seq[i - 3][0]
        if count >= 8 and (worst is None or count > worst[0]):
            worst = (count, start)
    return worst


def diagnose(res):
    """Return list of (tag, detail, tick_or_None) for the hero of one match."""
    h = _hero_team(res)
    st, seat, ticks = h["stats"], res["hero_seat"], max(1, res["ticks"])
    tags = []
    if h["startup_failed"]:
        tags.append(("STARTUP_FAILED", "; ".join(r for _, r in h["problems"][:2]), 0))
    real = [p for p in h["problems"] if p[0] > 0]
    if real:
        kinds = Counter(r for _, r in real)
        err = " ".join(h.get("stderr_tail", "").split())[-160:]
        tags.append(("PROTOCOL_OR_TIMEOUT", ", ".join(f"{k}x{v}" for k, v in kinds.items()) + f" (first at tick {real[0][0]})" + (f"; agent stderr: ...{err}" if err else ""), real[0][0]))
    if not h["alive"]:
        tags.append(("HERO_ELIMINATED", f"eliminated at tick {h['elim_tick']}", h["elim_tick"]))
    for ev in res["events"]:
        if ev["type"] != "DEATH" or ev["team"] != seat:
            continue
        who = f"{ev['kind']} {ev['unit']} at {tuple(ev['pos'])}"
        s = ev["sources"]
        if s.get("PULSE") and ev["in_pulse"]:
            tags.append(("DIED_TO_PULSE", f"{who} stood in announced PULSE area {s}", ev["tick"]))
        if ev["outside_zone"]:
            tags.append(("DIED_OUTSIDE_ZONE", f"{who} outside safe zone {s}", ev["tick"]))
        if s.get("HUNTER"):
            tags.append(("KILLED_BY_HUNTER", f"{who} {s}", ev["tick"]))
        if s.get("ATTACK") or s.get("HUNTER"):
            if ev["adjacent_enemies"] >= 2 or len(ev["killers"]) >= 2:
                tags.append(("OUTNUMBERED", f"{who}: {ev['adjacent_enemies']} adjacent, killers {ev['killers']}", ev["tick"]))
            elif "H" not in ev["killers"]:
                tags.append(("LOST_DUEL", f"{who} vs team {ev['killers']}", ev["tick"]))
            if ev["flux"] < 2:
                tags.append(("DIED_LOW_FLUX", f"{who} with {ev['flux']} Flux", ev["tick"]))
        if ev["ally_dist"] is not None and ev["ally_dist"] > 8:
            tags.append(("DIED_SPLIT", f"{who}, ally {ev['ally_dist']} tiles away", ev["tick"]))
    if st.get("first_capture_tick") is None or st["first_capture_tick"] > 40:
        tags.append(("LATE_FIRST_CAPTURE", f"first capture: {st.get('first_capture_tick', 'never')}", None))
    if h["relay_points"] == 0:
        tags.append(("NO_RELAY_POINTS", "0 relay points", None))
    if st.get("relays_lost", 0) >= 3:
        flips = [e["tick"] for e in res["events"] if e["type"] == "CAPTURE" and e["prev_owner"] == seat]
        tags.append(("RELAYS_LOST", f"{st['relays_lost']} flipped at ticks {flips[:6]}", flips[0] if flips else None))
    owned = st.get("relay_owned_ticks", 0)
    if owned >= 20 and st.get("relay_contested_ticks", 0) / owned > 0.4:
        tags.append(("RELAY_CONTESTED", f"{st['relay_contested_ticks']}/{owned} owned relay-ticks contested", None))
    if st.get("wait_both", 0) / ticks > 0.35:
        tags.append(("PASSIVE", f"{st['wait_both']}/{ticks} ticks both units WAIT", None))
    if st.get("low_flux_ticks", 0) / ticks > 0.4:
        tags.append(("FLUX_STARVED", f"{st['low_flux_ticks']}/{ticks} ticks under 2 Flux", None))
    if st.get("flux_wasted", 0) >= 12:
        tags.append(("FLUX_WASTED", f"{st['flux_wasted']} Flux lost at cap", None))
    if st.get("invalid_total", 0) >= 5:
        top = sorted(((k[8:], v) for k, v in st.items() if k.startswith("invalid_") and k != "invalid_total"), key=lambda kv: -kv[1])[:3]
        tags.append(("INVALID_ACTIONS", f"{st['invalid_total']} total; top {top}", None))
    if st.get("moves_blocked", 0) >= 15:
        tags.append(("BLOCKED_MOVES", f"{st['moves_blocked']} failed MOVEs", None))
    osc = _oscillation(res)
    if osc:
        tags.append(("OSCILLATING", f"{osc[0]} bounces starting tick {osc[1]}", osc[1]))
    if st.get("pulse_hits", 0) >= 2:
        tags.append(("PULSE_DAMAGE", f"{st['pulse_hits']} hits, {st.get('dmg_taken_PULSE', 0)} dmg", None))
    if st.get("zone_hits", 0) >= 2:
        tags.append(("ZONE_DAMAGE", f"{st['zone_hits']} hits, {st.get('dmg_taken_ZONE', 0)} dmg", None))
    return tags


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def f(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def leaderboard(results):
    rows = defaultdict(lambda: defaultdict(list))
    for r in results:
        for t in r["teams"]:
            d = rows[t["label"]]
            d["place"].append(t["place"])
            d["pts"].append(t["tournament_points"])
            d["relay"].append(t["relay_points"])
            d["hp"].append(t["hp"])
            d["deaths"].append(t["player_deaths"])
            d["alive"].append(1 if t["alive"] else 0)
            d["avg_ms"].append(t["avg_ms"])
            d["max_ms"].append(t["max_ms"])
            d["problems"].append(len([p for p in t["problems"]]))
            d["dmg"].append(t["stats"].get("dmg_dealt", 0))
    out = []
    for label, d in rows.items():
        out.append({"label": label, "matches": len(d["place"]), "avg_place": _avg(d["place"]), "avg_points": _avg(d["pts"]),
                    "wins": sum(1 for p in d["place"] if p <= 1) / len(d["place"]), "avg_relay": _avg(d["relay"]), "avg_hp": _avg(d["hp"]),
                    "avg_deaths": _avg(d["deaths"]), "survive": _avg(d["alive"]), "avg_ms": _avg(d["avg_ms"]),
                    "max_ms": max([x for x in d["max_ms"] if x is not None], default=None), "problems": sum(d["problems"])})
    return sorted(out, key=lambda r: -r["avg_points"])


def hero_breakdowns(results):
    by = {"seat (spawn corner)": defaultdict(list), "arena": defaultdict(list), "opponent present": defaultdict(list)}
    for r in results:
        h = _hero_team(r)
        by["seat (spawn corner)"][f"team {h['seat']}"].append(h["place"])
        by["arena"][r["arena"]].append(h["place"])
        for t in r["teams"]:
            if t["seat"] != r["hero_seat"]:
                by["opponent present"][t["label"]].append(h["place"])
    return {k: {kk: (len(v), _avg(v)) for kk, v in d.items()} for k, d in by.items()}


FIELD_KEYS = ["relay_points", "captures", "harvests", "dmg_dealt", "dmg_taken_ATTACK", "dmg_taken_HUNTER", "dmg_taken_PULSE", "dmg_taken_ZONE",
              "player_deaths", "flux_wasted", "invalid_total", "moves_blocked", "wait_both", "low_flux_ticks", "relays_lost"]


def field_compare(results):
    hero, field = defaultdict(list), defaultdict(list)
    for r in results:
        for t in r["teams"]:
            tgt = hero if t["seat"] == r["hero_seat"] else field
            for k in FIELD_KEYS:
                v = t["relay_points"] if k == "relay_points" else t["player_deaths"] if k == "player_deaths" else t["stats"].get(k, 0)
                tgt[k].append(v)
    return {k: (_avg(hero[k]), _avg(field[k])) for k in FIELD_KEYS}


def tag_table(results, tags_by_match):
    n = len(results)
    places = {r["match_id"]: _hero_team(r)["place"] for r in results}
    overall = _avg(list(places.values()))
    rows = []
    for tag in TAG_HELP:
        with_tag = [m for m, ts in tags_by_match.items() if any(t[0] == tag for t in ts)]
        if not with_tag:
            continue
        without = [p for m, p in places.items() if m not in with_tag]
        ap = _avg([places[m] for m in with_tag])
        base = _avg(without) if len(without) >= 3 else overall  # tiny 'without' groups are noise
        rows.append({"tag": tag, "matches": len(with_tag), "share": len(with_tag) / n, "avg_place_with": ap, "avg_place_without": _avg(without),
                     "impact": len(with_tag) * (ap - base), "examples": with_tag[:3]})
    return sorted(rows, key=lambda r: (r["tag"] in CRITICAL, r["impact"]), reverse=True)


# ------------------------------------------------------------------ files
def ascii_board(obs, hero_team):
    grid = [["." for _ in range(20)] for _ in range(20)]
    for t in obs["terrain"]:
        grid[t["y"]][t["x"]] = {"WALL": "#", "CONTROL_RELAY": "R", "FLUX_WELL": "w"}[t["kind"]]
    for w in obs["wells"]:
        if w["charged"]:
            grid[w["position"]["y"]][w["position"]["x"]] = "W"
    tick = obs["tick"]
    for g in obs["warden_telegraphs"]:
        mark = {"PULSE": "~", "SEAL": "=", "HUNT": "!", "CORRUPT": "c"}[g["kind"]]
        active = g["starts_at_tick"] <= tick or g["kind"] == "HUNT"
        for p in g["tiles"]:
            if grid[p["y"]][p["x"]] in ".wW":
                grid[p["y"]][p["x"]] = mark if active or g["kind"] != "PULSE" else mark
    for u in obs["visible_enemies"]:
        grid[u["y"]][u["x"]] = "h" if u["kind"] == "HUNTER" else str(u["team_id"])
    for u in obs["team"]["units"]:
        grid[u["y"]][u["x"]] = "S" if u["kind"] == "STRIDER" else "B"
    lines = ["    " + "".join(str(i % 10) for i in range(20))]
    lines += [f"{y:>3} " + "".join(row) for y, row in enumerate(grid)]
    lines.append("    S/B = your Strider/Bulwark, 0-3 enemy teams, h hunter, # wall, R relay, W/w well (charged/empty), ~ PULSE, = SEAL, ! HUNT, c CORRUPT")
    return "\n".join(lines)


def write_trace(res, path):
    seat = res["hero_seat"]
    wardens = defaultdict(list)
    for e in res["events"]:
        if e["type"] in ("WARDEN", "HUNTER_SPAWN", "CAPTURE", "CAPTURE_CLASH", "REVIVE", "ELIMINATED"):
            wardens[e["tick"]].append(e)
    lines = [f"# hero trace  match={res['match_id']} arena={res['arena']} seat={seat} label={_hero_team(res)['label']}",
             "# format: tick | flux before->after | per unit: id pos hp  requested => final  -> end pos hp | events", ""]
    for t in sorted(res["trace"]):
        tr = res["trace"][t].get(seat)
        if tr is None:
            continue
        parts = []
        for u in tr["units"]:
            invalid = f" [INVALID {u['reason']}]" if not u["valid"] else ""
            parts.append(f"{u['kind'][0]}{u['id']} {tuple(u['pos'])} hp{u['hp']} {u['requested']}{invalid} -> {tuple(u.get('end_pos', u['pos']))} hp{u.get('end_hp', u['hp'])}")
        notes = list(tr["events"])
        for e in wardens.get(t, []):
            if e["type"] == "WARDEN":
                notes.append(f"warden {e['kind']} {e['tiles'][:1]}...")
            elif e["type"] == "CAPTURE":
                notes.append(f"relay{e['relay']} captured by team{e['team']}")
            elif e["type"] == "CAPTURE_CLASH":
                notes.append(f"relay{e['relay']} capture clash {e['teams']}")
            else:
                notes.append(e["type"] + " " + str({k: v for k, v in e.items() if k not in ('tick', 'type')}))
        lines.append(f"t{t:03d} | flux {tr['flux']}->{tr.get('flux_end', '?')} | " + " | ".join(parts) + (" | " + "; ".join(notes) if notes else ""))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_repro(res, tags, out_dir):
    """One file per hero death / hero-tagged tick: the last observations before it, so you can re-run your agent on them."""
    seat, written = res["hero_seat"], []
    ticks = sorted({t[2] for t in tags if t[2]})
    for tick in ticks[:6]:
        frames = [res["hero_obs"][t] for t in range(max(1, tick - 3), tick + 1) if t in res["hero_obs"]]
        if not frames:
            continue
        recorded = {str(t): res["hero_reply"].get(t) for t in range(max(1, tick - 3), tick + 1)}
        why = "; ".join(f"{a}: {b}" for a, b, c in tags if c == tick)
        p = Path(out_dir) / f"{res['match_id']}_t{tick:03d}.json"
        p.write_text(json.dumps({"note": f"hero seat {seat}, tick {tick}: {why}", "frames": frames, "recorded_replies": recorded}), encoding="utf-8")
        written.append(str(p))
    return written


def write_reports(results, out_dir, hero_label, bad_place=3, save_replays="bad", precomputed_tags_by_match=None):
    out = Path(out_dir)
    for sub in ("replays", "traces", "repro"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    tags_by_match = precomputed_tags_by_match or {r["match_id"]: diagnose(r) for r in results}
    board = leaderboard(results)
    breakdown = hero_breakdowns(results)
    tagrows = tag_table(results, tags_by_match)
    field = field_compare(results)
    bad = []
    for r in sorted(results, key=lambda r: r["match_id"]):
        h, tags = _hero_team(r), tags_by_match[r["match_id"]]
        is_bad = h["place"] >= bad_place or any(t[0] in CRITICAL for t in tags)
        files = {}
        if is_bad or save_replays in ("all", "pre_saved"):
            if save_replays == "pre_saved":
                replay_file = out / "replays" / f"{r['match_id']}.json"
                trace_file = out / "traces" / f"{r['match_id']}.txt"
                if replay_file.is_file():
                    files["replay"] = f"replays/{r['match_id']}.json"
                if trace_file.is_file():
                    files["trace"] = f"traces/{r['match_id']}.txt"
                files["repro"] = [str(p.relative_to(out)) for p in sorted((out / "repro").glob(f"{r['match_id']}_t*.json"))]
            else:
                if save_replays != "none":
                    files["replay"] = f"replays/{r['match_id']}.json"
                    (out / files["replay"]).write_text(json.dumps(r["replay"]), encoding="utf-8")
                write_trace(r, out / "traces" / f"{r['match_id']}.txt")
                files["trace"] = f"traces/{r['match_id']}.txt"
                files["repro"] = [str(Path(p).relative_to(out)) for p in write_repro(r, tags, out / "repro")]
        if is_bad:
            bad.append({"match": r["match_id"], "arena": r["arena"], "seat": h["seat"], "place": h["place"], "relay_points": h["relay_points"],
                        "opponents": [t["label"] for t in r["teams"] if t["seat"] != h["seat"]], "tags": [list(t) for t in tags], "files": files})
    # ---------------- markdown
    n = len(results)
    hero_places = [_hero_team(r)["place"] for r in results]
    L = [f"# DEADLOCK arena-lab report: `{hero_label}`", "",
         f"{n} matches. Hero placed: " + ", ".join(f"{p}{'st' if p == 1 else 'nd' if p == 2 else 'rd' if p == 3 else 'th'}: {hero_places.count(p)}" for p in (1, 2, 3, 4)) +
         f". Bad matches (placed {bad_place}+ or critical fault): **{len(bad)}**.", "",
         "> Local approximation of the rules, not the official judge. Use it to find relative weaknesses, not to predict exact scores.", "",
         "## Leaderboard", "", "| agent | matches | avg place | avg pts | win % | relay pts | HP left | deaths | survive % | avg ms | max ms | faults |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for b in board:
        mark = " **(hero)**" if b["label"] == hero_label else ""
        L.append(f"| {b['label']}{mark} | {b['matches']} | {f(b['avg_place'])} | {f(b['avg_points'])} | {b['wins'] * 100:.0f} | {f(b['avg_relay'])} | {f(b['avg_hp'], 1)} | {f(b['avg_deaths'])} | {b['survive'] * 100:.0f} | {f(b['avg_ms'], 1)} | {f(b['max_ms'], 0)} | {b['problems']} |")
    L += ["", "## Where is the hero weak? (ranked by impact)", "",
          "`impact` = matches with the tag x (avg place with tag - avg place without). Higher = fix this first. Critical faults are always on top.", "",
          "| problem | matches | share | avg place with | avg place without | impact | meaning |", "|---|---|---|---|---|---|---|"]
    for t in tagrows:
        L.append(f"| **{t['tag']}** | {t['matches']} | {t['share'] * 100:.0f}% | {f(t['avg_place_with'])} | {f(t['avg_place_without'])} | {t['impact']:+.1f} | {TAG_HELP[t['tag']]} |")
    if not tagrows:
        L.append("| _no problems detected_ | | | | | | |")
    L += ["", "## Hero vs the rest of the field (per-match averages)", "", "| metric | hero | field avg |", "|---|---|---|"]
    L += [f"| {k} | {f(a)} | {f(b)} |" for k, (a, b) in field.items()]
    L += ["", "## Hero average place by situation", ""]
    for title, d in breakdown.items():
        L += [f"**{title}**", "", "| value | matches | avg place |", "|---|---|---|"]
        L += [f"| {k} | {c} | {f(a)} |" for k, (c, a) in sorted(d.items(), key=lambda kv: -(kv[1][1] or 0))]
        L.append("")
    L += ["## Bad matches (worst first)", ""]
    for b in sorted(bad, key=lambda b: (-b["place"], b["relay_points"]))[:25]:
        L.append(f"### {b['match']}: placed {b['place']}  |  arena `{b['arena']}`  |  team seat {b['seat']}  |  vs {', '.join(b['opponents'])}")
        for tag, detail, tick in b["tags"]:
            L.append(f"- **{tag}**" + (f" @t{tick}" if tick else "") + f": {detail}")
        fl = b["files"]
        if fl:
            L.append(f"- files: " + ", ".join(f"[{k}]({v})" for k, v in fl.items() if isinstance(v, str)) + (", repro: " + ", ".join(f"`{p}`" for p in fl.get("repro", [])) if fl.get("repro") else ""))
        L.append("")
    if len(bad) > 25:
        L.append(f"_...and {len(bad) - 25} more in summary.json_\n")
    (out / "summary.md").write_text("\n".join(L), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"hero": hero_label, "leaderboard": board, "problems": tagrows, "field": field, "breakdown": {k: {kk: list(vv) for kk, vv in v.items()} for k, v in breakdown.items()}, "bad_matches": bad}, indent=1), encoding="utf-8")
    with open(out / "matches.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["match", "arena", "seed", "ticks", "seat", "agent", "is_hero", "place", "tournament_pts", "relay_points", "hp", "alive", "deaths", "avg_ms", "max_ms", "faults", "hero_tags"])
        for r in results:
            for t in r["teams"]:
                w.writerow([r["match_id"], r["arena"], r["seed"], r["ticks"], t["seat"], t["label"], int(t["seat"] == r["hero_seat"]), t["place"], t["tournament_points"],
                            t["relay_points"], t["hp"], int(t["alive"]), t["player_deaths"], f(t["avg_ms"], 1), f(t["max_ms"], 0), len(t["problems"]),
                            ",".join(sorted({x[0] for x in tags_by_match[r["match_id"]]})) if t["seat"] == r["hero_seat"] else ""])
    return {"board": board, "tags": tagrows, "bad": bad, "tags_by_match": tags_by_match, "field": field, "breakdown": breakdown}
