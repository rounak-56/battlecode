#!/usr/bin/env python3
"""Check protocol and report opening-snapshot action substitutions on public fixtures.

Use --starter for the official starter strategy regressions, or --strict-actions
to fail on predicted individual WAIT substitutions. Neither option changes the
engine rules. General mode permits legal strategies that differ from the starter.

This is a local action-scenario runner, not a complete game simulator. It does
not calculate scores, reproduce the official Warden policy, sandbox agents or
predict official results.
"""

from __future__ import annotations

import argparse
import os
import selectors
import select
import signal
import time
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "practice" / "scenarios.json"
MAX_REPLY_BYTES = 16 * 1024
ACTION_COSTS = {"MOVE":0, "ATTACK":2, "DEFEND":1, "HARVEST":0, "CAPTURE":1, "SCAN":1, "WAIT":0}
MOVE_DELTAS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
ALLOWED_ACTIONS = {
    "MOVE", "ATTACK", "DEFEND", "HARVEST", "CAPTURE", "SCAN", "WAIT"
}
WARNED_KINDS = {"PULSE", "SEAL", "HUNT"}


def _unit(data, team_id):
    kind = data["kind"]
    return {
        "id": data["id"],
        "team_id": data.get("team_id", team_id),
        "kind": kind,
        "x": data["x"],
        "y": data["y"],
        "hp": data.get("hp", 6 if kind == "STRIDER" else 10),
        "immune": data.get("immune", False),
    }


def _observation(document, scenario):
    team_id = document["team_id"]
    units = [_unit(value, team_id) for value in scenario.get("units", [])]
    enemies = [
        _unit(value, value.get("team_id", team_id + 1))
        for value in scenario.get("enemies", [])
    ]
    relays = [
        {
            "id": value["id"],
            "x": value["x"],
            "y": value["y"],
            "owner_team_id": value.get("owner_team_id"),
            "contested": value.get("contested", False),
            "corrupted": value.get("corrupted", False),
            "uncontested_owner_ticks": 0,
        }
        for value in scenario.get("relays", [])
    ]
    observation = {
        "match_id": scenario.get("match_id", document["match_id"] + ":" + scenario["id"]),
        "tick": scenario["tick"],
        "team": {"id": team_id, "flux": scenario.get("flux", 6), "units": units},
        "visible_enemies": enemies,
        "terrain": scenario.get("terrain", []),
        "wells": scenario.get("wells", []),
        "relays": relays,
        "warden_telegraphs": scenario.get("warden_telegraphs", []),
        "phase_four": scenario.get("phase_four"),
    }
    return observation


def _request_lines(document):
    match_id = document["match_id"]
    requests = [{"match_id": match_id, "tick": 0, "observation": {"warmup": True}}]
    for scenario in document["scenarios"]:
        observation = _observation(document, scenario)
        request = {
            "match_id": observation["match_id"],
            "tick": scenario["tick"],
            "observation": observation,
        }
        encoded = json.dumps(request, separators=(",", ":"), sort_keys=True).encode()
        if len(encoded) > 16 * 1024:
            raise ValueError(f"scenario {scenario['id']} exceeds the observation cap")
        requests.append(request)
    return requests


def _warning_tiles(observation, next_tick):
    result = set()
    for warning in observation["warden_telegraphs"]:
        if (
            warning["kind"] in WARNED_KINDS
            and warning["starts_at_tick"] <= (observation["tick"] if warning["kind"] == "SEAL" else next_tick) and observation["tick"] <= warning["ends_after_tick"]
        ):
            result.update((tile["x"], tile["y"]) for tile in warning["tiles"])
    return result


class ProtocolError(ValueError):
    """Malformed wire response; unlike a tactical error, this fails an attempt."""


class ActionCheckError(ValueError):
    """Strict-mode tactical WAIT substitution; not a malformed response."""


class StrategyError(ValueError):
    """An official-starter expectation failed, not a universal legality rule."""


def _integer(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def _validate_protocol_response(response, request):
    if getattr(response,"duplicate_fields",set()) & {"match_id","tick","status","actions","priority"}:
        raise ProtocolError("duplicate required protocol field")
    if not isinstance(response, dict):
        raise ProtocolError("reply must be a JSON object")
    if not isinstance(response.get("match_id"), str) or not _integer(response.get("tick"), 65535):
        raise ProtocolError("missing or malformed match_id/tick")
    if response["match_id"] != request["match_id"] or response["tick"] != request["tick"]:
        raise ProtocolError("mismatched match ID or tick")
    # The worker defaults omitted actions/priority to empty arrays. Unknown
    # fields are ignored by its decoder; do not invent stricter wire rules.
    actions, priority = response.get("actions", []), response.get("priority", [])
    if not isinstance(actions, list) or len(actions) > 2:
        raise ProtocolError("response must contain at most two actions")
    if not isinstance(priority, list) or len(priority) > 2 or any(not _integer(x, 65535) for x in priority):
        raise ProtocolError("priority must contain at most two uint16 IDs")
    if request["tick"] == 0:
        if response.get("status") != "READY" or actions or priority:
            raise ProtocolError("invalid READY handshake")
    elif response.get("status") is not None:
        raise ProtocolError("unexpected status after READY")
    for action in actions:
        if not isinstance(action, dict) or not _integer(action.get("unit_id"), 65535):
            raise ProtocolError("action needs a uint16 unit_id")
        name = action.get("action")
        known={"unit_id","action"}|({"direction","steps"} if name=="MOVE" else {"target_unit_id"} if name=="ATTACK" else {"relay_id"} if name=="CAPTURE" else set())
        if getattr(action,"duplicate_fields",set()) & known:raise ProtocolError("duplicate action field")
        if not isinstance(name, str) or name not in ALLOWED_ACTIONS:
            raise ProtocolError("invalid action enum")
        if name == "MOVE" and (not isinstance(action.get("direction"), str) or action.get("direction") not in MOVE_DELTAS or not _integer(action.get("steps"), 255)):
            raise ProtocolError("MOVE needs a cardinal direction and uint8 steps")
        if name == "ATTACK" and not _integer(action.get("target_unit_id"), 65535):
            raise ProtocolError("ATTACK needs a uint16 target_unit_id")
        if name == "CAPTURE" and not _integer(action.get("relay_id"), 255):
            raise ProtocolError("CAPTURE needs a uint8 relay_id")
    return actions


def _gameplay_report(response, request, last_defend=None):
    """Opening-snapshot action checks, not a collision/combat simulator.

    Return WAIT substitutions rather than calling well-formed tactical errors
    protocol failures. Only successful, affordable DEFEND reservations update
    cooldown history. Hidden state and movement outcomes require the engine.
    """
    actions = _validate_protocol_response(response, request)
    state = request["observation"]
    own = {u["id"]: u for u in state["team"]["units"]}
    visible = {u["id"]: u for u in state["visible_enemies"]}
    relays = {r["id"]: r for r in state["relays"]}
    history = last_defend if last_defend is not None else {}
    by_id = {a["unit_id"]: a for a in actions}
    duplicates = {a["unit_id"] for a in actions if sum(b["unit_id"] == a["unit_id"] for b in actions) > 1}
    priority = {uid: i for i, uid in enumerate(response.get("priority", []))}
    def rank(uid):
        u = own.get(uid) or visible.get(uid)
        default = {"STRIDER": 0, "BULWARK": 1}.get(u["kind"], 2) if u else 3
        return priority.get(uid, 65536), default, uid
    flux = state["team"]["flux"]
    report = []
    static = {(t["x"],t["y"]) for t in state["terrain"] if t["kind"] in ("WALL","CONTROL_RELAY")}
    static.update((r["x"],r["y"]) for r in state["relays"])
    seals = {(t["x"],t["y"]) for w in state["warden_telegraphs"] if w["kind"] == "SEAL" and w["starts_at_tick"] <= state["tick"] <= w["ends_after_tick"] for t in w["tiles"]}
    occupied = {(u["x"],u["y"]) for u in [*own.values(),*visible.values()]}
    for uid in sorted(by_id, key=rank):
        action = by_id[uid];name = action["action"];unit = own.get(uid)
        reason = None;notes = []
        if uid in duplicates:
            reason = "DUPLICATE_UNIT_ACTION"
        elif unit is None:
            reason = "UNIT_NOT_OWNED_BY_TEAM" if uid in visible else "UNKNOWN_UNIT"
        elif unit["hp"] <= 0:
            reason = "UNIT_NOT_ALIVE"
        elif name == "MOVE":
            maximum = 2 if unit["kind"] == "STRIDER" else 1
            if not 1 <= action["steps"] <= maximum:
                reason = "INVALID_MOVE_STEPS"
            else:
                dx,dy = MOVE_DELTAS[action["direction"]]
                for n in range(1,action["steps"]+1):
                    p = unit["x"]+dx*n,unit["y"]+dy*n
                    if not (0 <= p[0] < 20 and 0 <= p[1] < 20):notes.append("OUT_OF_BOUNDS_MOVEMENT_BLOCKER")
                    if p in static:notes.append("STATIC_MOVEMENT_BLOCKER")
                    if p in seals:notes.append("ACTIVE_SEAL_MOVEMENT_BLOCKER")
                    if p in occupied:notes.append("OCCUPIED_AT_OPENING_OUTCOME_REQUIRES_ENGINE")
                notes.append("MOVEMENT_OUTCOME_REQUIRES_ENGINE")
        elif name == "ATTACK":
            target = visible.get(action["target_unit_id"]) or own.get(action["target_unit_id"])
            if unit["immune"]:reason = "SPAWN_IMMUNITY"
            elif target is None or target["hp"] <= 0:reason = "UNKNOWN_TARGET"
            elif target["immune"]:reason = "TARGET_SPAWN_IMMUNITY"
            elif target.get("team_id") == state["team"]["id"]:reason = "FRIENDLY_TARGET"
            elif abs(unit["x"]-target["x"])+abs(unit["y"]-target["y"]) != 1:reason = "TARGET_NOT_ADJACENT_AT_TICK_START"
        elif name == "DEFEND":
            if history.get(uid) == state["tick"]-1:reason = "DEFEND_COOLDOWN"
        elif name == "HARVEST":
            well = next((w for w in state["wells"] if w["position"] == {"x":unit["x"],"y":unit["y"]}),None)
            if well is None:reason = "NOT_ON_FLUX_WELL"
            elif not well["charged"]:reason = "FLUX_WELL_EMPTY"
        elif name == "CAPTURE":
            relay = relays.get(action["relay_id"])
            if unit["immune"]:reason = "SPAWN_IMMUNITY"
            elif relay is None:reason = "UNKNOWN_RELAY"
            elif abs(unit["x"]-relay["x"])+abs(unit["y"]-relay["y"]) != 1:reason = "RELAY_NOT_ADJACENT_AT_TICK_START"
        cost = ACTION_COSTS[name]
        if reason is None and cost > flux:reason = "INSUFFICIENT_FLUX"
        accepted = reason is None
        if accepted:
            flux -= cost
            if name == "DEFEND":history[uid] = state["tick"]
        report.append(dict(unit_id=uid,requested=name,effective=name if accepted else "WAIT",reason=reason,
                           reserved_flux=cost if accepted else 0,movement_notes=sorted(set(notes))))
    return report


def _validate_response(response, request, scenario=None, *, starter=False, history=None, strict_actions=False):
    actions = _validate_protocol_response(response, request)
    report = _gameplay_report(response, request, history)
    substitutions = [r for r in report if r["reason"]]
    if (strict_actions or starter) and substitutions:
        raise ActionCheckError("in-game WAIT substitution (not a protocol error): " + str(substitutions))
    if starter:
        return _validate_starter_strategy(response, request, scenario or {})
    return {a["unit_id"]:a for a in actions}


def _validate_starter_strategy(response, request, scenario):
    observation = request["observation"]
    actions = response.get("actions", [])
    action_by_unit = {a["unit_id"]:a for a in actions}
    own = {u["id"]:u for u in observation["team"]["units"]}
    danger = _warning_tiles(observation, observation["tick"] + 1)
    costs = sum(ACTION_COSTS[a["action"]] for a in actions)
    movement_end = {}
    blocked = {(t["x"],t["y"]) for t in observation["terrain"] if t["kind"] in ("WALL","CONTROL_RELAY")}
    occupied = {(u["x"],u["y"]) for u in [*own.values(),*observation["visible_enemies"]]}
    active_seals = {(t["x"],t["y"]) for w in observation["warden_telegraphs"] if w["kind"] == "SEAL" and w["starts_at_tick"] <= observation["tick"] <= w["ends_after_tick"] for t in w["tiles"]}
    for uid,action in action_by_unit.items():
        if action["action"] == "MOVE":
            dx,dy = MOVE_DELTAS[action["direction"]];u = own[uid]
            for n in range(1,action["steps"]+1):
                p = u["x"]+dx*n,u["y"]+dy*n
                if not (0 <= p[0] < 20 and 0 <= p[1] < 20) or p in blocked or p in active_seals or p in occupied:
                    raise StrategyError("starter chose a blocked or conservatively occupied route")
            if p in danger:raise StrategyError("starter did not avoid an imminent warning")
            movement_end[uid] = p
    if len(set(movement_end.values())) != len(movement_end):
        raise StrategyError("starter planned competing allied destinations")
    expected = scenario.get("expect", {})
    if expected.get("empty_actions") and actions:
        raise StrategyError("expected an empty action bundle")
    if "action" in expected:
        action = action_by_unit.get(expected["unit_id"])
        if action is None or action["action"] != expected["action"]:
            raise StrategyError(f"expected {expected['action']} for unit {expected['unit_id']}")
        if "steps" in expected and action.get("steps") != expected["steps"]:
            raise StrategyError(f"expected {expected['steps']}-step movement")
    if "no_action" in expected:
        action = action_by_unit.get(expected["unit_id"])
        if action and action["action"] == expected["no_action"]:
            raise StrategyError(f"unexpected {expected['no_action']} action")
    if "no_action_any" in expected:
        action = action_by_unit.get(expected["unit_id"])
        if action and action["action"] in expected["no_action_any"]:
            raise StrategyError("immune unit attempted a forbidden action")
    if "max_action_cost" in expected and costs > expected["max_action_cost"]:
        raise StrategyError("shared Flux action cost exceeded scenario budget")
    if "must_leave_warning" in expected:
        unit_id = expected["must_leave_warning"]
        if unit_id not in movement_end or movement_end[unit_id] in danger:
            raise StrategyError("unit did not leave its imminent warning tile")
    if "move_not_into_warning" in expected:
        unit_id = expected["move_not_into_warning"]
        if unit_id not in movement_end or movement_end[unit_id] in danger:
            raise StrategyError("unit did not route around the active SEAL blocker")
    if "move_closer_to_safe_zone" in expected:
        unit_id = expected["move_closer_to_safe_zone"]
        phase = observation["phase_four"]
        before = min(
            abs(own[unit_id]["x"] - center["x"]) + abs(own[unit_id]["y"] - center["y"])
            for center in phase["safe_zone_center_tiles"]
        )
        after_point = movement_end.get(unit_id)
        if after_point is None:
            raise StrategyError("unit did not move toward the shrinking safe zone")
        after = min(
            abs(after_point[0] - center["x"]) + abs(after_point[1] - center["y"])
            for center in phase["safe_zone_center_tiles"]
        )
        if after >= before:
            raise StrategyError("movement did not get closer to the safe zone")
    if "inside_radius" in expected:
        unit_id = expected["unit_id"]
        final = movement_end.get(unit_id, (own[unit_id]["x"], own[unit_id]["y"]))
        if min(abs(final[0]-c["x"])+abs(final[1]-c["y"]) for c in observation["phase_four"]["safe_zone_center_tiles"]) > expected["inside_radius"]:
            raise StrategyError("unit did not reach an available safe tile")
    if "harvest_count" in expected and sum(a["action"] == "HARVEST" for a in actions) != expected["harvest_count"]:
        raise StrategyError("unnecessary duplicate harvest at near-full Flux")
    if "capture_count" in expected and sum(a["action"] == "CAPTURE" for a in actions) != expected["capture_count"]:
        raise StrategyError("unexpected count of capture attempts")
    return action_by_unit


def _parse_protocol_line(line):
    def invalid_constant(value):
        raise ProtocolError("non-JSON numeric constant: " + value)
    class WireObject(dict):
        def __init__(self,pairs):
            super().__init__();self.duplicate_fields=set()
            for key,value in pairs:
                if key in self:self.duplicate_fields.add(key)
                self[key]=value
    try:
        return json.loads(line.decode("utf-8"), parse_constant=invalid_constant, object_pairs_hook=WireObject)
    except (UnicodeDecodeError,json.JSONDecodeError) as error:
        raise ProtocolError("protocol channel is not valid UTF-8 NDJSON") from error


def _execute(command, requests, *, diagnostics=None, tick_timeout=1.0, startup_timeout=5.0):
    """Protected protocol pipe + concurrently drained, bounded diagnostics.

    Like official launch, ordinary stdout/stderr are diagnostic streams from
    process initialization onward. SDK replies use DEADLOCK_PROTOCOL_FD. Retain
    64 KiB per process and discard excess, matching worker retention policy.
    """
    protocol_read, protocol_write = os.pipe()
    diagnostic_read, diagnostic_write = os.pipe()
    process = None
    selector = selectors.DefaultSelector()
    retained = bytearray(); diagnostic_bytes = 0; pending = bytearray()
    replies,timings,sizes = [],[],[]
    eof = set()
    ready_received = False
    failure = None
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=diagnostic_write,
            stderr=diagnostic_write, env=dict(os.environ, DEADLOCK_PROTOCOL_FD=str(protocol_write)),
            pass_fds=(protocol_write,), start_new_session=True)
        os.close(protocol_write); protocol_write = None
        os.close(diagnostic_write); diagnostic_write = None
        for fd,name in [(protocol_read,"protocol"),(diagnostic_read,"diagnostic")]:
            os.set_blocking(fd,False);selector.register(fd,selectors.EVENT_READ,name)
        input_fd = process.stdin.fileno();os.set_blocking(input_fd,False)

        def collect(timeout):
            nonlocal diagnostic_bytes
            for key,event in selector.select(max(0,timeout)):
                if key.data == "input":
                    yield key,event
                    continue
                try:chunk = os.read(key.fd,4096)
                except BlockingIOError:continue
                if not chunk:
                    eof.add(key.data);selector.unregister(key.fd)
                elif key.data == "diagnostic":
                    diagnostic_bytes += len(chunk)
                    retained.extend(chunk[:max(0,65536-len(retained))])
                else:
                    pending.extend(chunk)
                    first_line = pending.find(b"\n")
                    if (first_line < 0 and len(pending) >= MAX_REPLY_BYTES) or first_line+1 > MAX_REPLY_BYTES:
                        raise ProtocolError("reply exceeds 16 KiB")

        for index,request in enumerate(requests):
            encoded = json.dumps(request,separators=(",", ":")).encode()+b"\n"
            start = time.perf_counter();deadline = start+(startup_timeout if index==0 else tick_timeout)
            offset = 0;stale_lines = 0;stale_bytes = 0
            selector.register(input_fd,selectors.EVENT_WRITE,"input")
            while True:
                if time.perf_counter() >= deadline:
                    raise ProtocolError(f"READY exceeded {startup_timeout*1000:,.0f} ms" if index==0 else f"tick exceeded {tick_timeout*1000:,.0f} ms for both units")
                if offset == len(encoded) and b"\n" in pending:
                    line,_,tail = pending.partition(b"\n");pending = bytearray(tail)
                    if len(line)+1 > MAX_REPLY_BYTES:raise ProtocolError("reply exceeds 16 KiB")
                    reply = _parse_protocol_line(line)
                    if isinstance(reply,dict) and reply.get("match_id")==request["match_id"] and _integer(reply.get("tick"),65535) and reply["tick"] < request["tick"]:
                        _validate_protocol_response(reply,dict(request,tick=reply["tick"]))
                        stale_lines += 1;stale_bytes += len(line)+1
                        if stale_lines>16 or stale_bytes>65536:raise ProtocolError("stale protocol output limit exceeded")
                        continue
                    _validate_protocol_response(reply,request)
                    if index == 0:ready_received = True
                    replies.append(reply);timings.append((time.perf_counter()-start)*1000);sizes.append(len(line)+1)
                    break
                if "protocol" in eof:raise ProtocolError("protocol pipe closed before a complete reply")
                for key,event in collect(deadline-time.perf_counter()):
                    try:written = os.write(input_fd,encoded[offset:offset+4096])
                    except BrokenPipeError as error:raise ProtocolError("agent closed input or crashed") from error
                    except BlockingIOError:continue
                    offset += written
                    if offset == len(encoded):selector.unregister(input_fd)
        process.stdin.close()
        if pending:raise ProtocolError("unexpected extra protocol output")
        deadline = time.perf_counter()+5.0
        while len(eof)<2 or process.poll() is None:
            if time.perf_counter()>=deadline:raise ProtocolError("agent did not close its pipes and exit after input EOF")
            for _ in collect(min(.05,deadline-time.perf_counter())):pass
            if pending:raise ProtocolError("unexpected extra protocol output")
        if process.returncode!=0:raise ProtocolError(f"agent exited with status {process.returncode}")
        if pending:raise ProtocolError("unexpected extra protocol output")
        return replies,timings,sizes
    except (ValueError,OSError) as error:
        failure = ProtocolError(str(error))
        raise failure from error
    finally:
        selector.close()
        if process is not None:
            if process.poll() is None or len(eof)<2:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            process.wait(timeout=5)
            if not process.stdin.closed:process.stdin.close()
            # Collect bytes already emitted before failure/exit. This is bounded
            # postmortem cleanup, never extra time to deliver a tick response.
            os.set_blocking(diagnostic_read,False)
            drain_deadline = time.perf_counter()+1.0
            while time.perf_counter()<drain_deadline:
                try:chunk = os.read(diagnostic_read,4096)
                except BlockingIOError:
                    select.select([diagnostic_read],[],[],max(0,drain_deadline-time.perf_counter()))
                    continue
                if not chunk:break
                diagnostic_bytes += len(chunk)
                retained.extend(chunk[:max(0,65536-len(retained))])
        if failure is not None and retained:
            failure.args=(str(failure)+"\nRetained diagnostics (last 4 KiB):\n"+retained[-4096:].decode("utf-8",errors="replace"),)
        if diagnostics is not None:
            diagnostics.update(retained=bytes(retained),total_bytes=diagnostic_bytes,
                               truncated=diagnostic_bytes>len(retained),ready_received=ready_received)
        for fd in (protocol_read,diagnostic_read,protocol_write,diagnostic_write):
            if fd is not None:
                try:os.close(fd)
                except OSError:pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", action="store_true", help="also enforce official-starter strategy regressions")
    parser.add_argument("--strict-actions", action="store_true", help="fail on predicted tactical WAIT substitutions; not protocol failures")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="agent command: ./agent or python3.12 sdk/python3.12/starter_agent.py")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("provide an agent command")
    document = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    # Check phase fixtures against the published contraction timetable.
    contractions = ((111,116,14),(121,126,10),(131,136,7),(141,146,4),(151,156,2))
    for case in document["scenarios"]:
        phase = case.get("phase_four")
        if phase is not None:
            tick = case["tick"]
            active = [radius for _, starts, radius in contractions if starts <= tick]
            upcoming = next((dict(warning_at_tick=w, starts_at_tick=t, safe_radius=r) for w,t,r in contractions if t > tick), None)
            if tick < 111 or phase["safe_radius"] != (active[-1] if active else 18) or phase["next_contraction"] != upcoming:
                raise ValueError("phase fixture differs from published timetable: " + case["id"])
    # Independent scenarios use fresh matches. Named sequences share a process
    # so cooldown and callbacks are tested across actual consecutive ticks.
    groups = []
    for scenario in document["scenarios"]:
        identity = scenario.get("match_id", document["match_id"] + ":" + scenario["id"])
        if groups and groups[-1][0] == identity:
            groups[-1][1].append(scenario)
        else:
            groups.append((identity, [scenario]))
    tick_times, startup_times, sizes = [], [], []
    substitution_count = 0
    varying_sequences = 0
    try:
        for identity, scenarios in groups:
            subset = dict(document, match_id=identity, scenarios=[dict(s, match_id=identity) for s in scenarios])
            requests = _request_lines(subset)
            diagnostics = {}
            replies, timings, output_sizes = _execute(command, requests, diagnostics=diagnostics)
            if diagnostics["total_bytes"]:
                print(f"DIAGNOSTICS {identity}: retained {len(diagnostics['retained'])} of {diagnostics['total_bytes']} bytes; truncated={diagnostics['truncated']}",file=sys.stderr)
                print(diagnostics["retained"][:4096].decode("utf-8",errors="replace"),file=sys.stderr)
            repeated, _, _ = _execute(command, requests)
            if replies != repeated:
                varying_sequences += 1
                if args.starter:
                    raise StrategyError("nondeterministic starter replies for identical observation sequence")
                print("VARIATION (not a protocol failure) " + identity)
            previous_defend = {}
            for scenario, request, response in zip(scenarios, requests[1:], replies[1:]):
                gameplay = _gameplay_report(response,request,previous_defend)
                substituted = [r for r in gameplay if r["reason"]]
                substitution_count += len(substituted)
                if substituted:
                    print("GAMEPLAY "+scenario["id"]+" "+json.dumps(substituted,sort_keys=True))
                if (args.strict_actions or args.starter) and substituted:
                    raise ActionCheckError("in-game WAIT substitutions: "+str(substituted))
                if args.starter:
                    _validate_starter_strategy(response,request,scenario)
                print(("PROTOCOL PASS; GAMEPLAY WAIT " if substituted else "PASS ") + scenario["id"])
            startup_times.append(timings[0]); tick_times.extend(timings[1:]); sizes.extend(output_sizes)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        layer = "protocol/process" if isinstance(error,(ProtocolError,OSError,subprocess.TimeoutExpired)) else "starter strategy" if isinstance(error,StrategyError) else "action check" if isinstance(error,ActionCheckError) else "fixture configuration"
        print(f"{layer} check failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"scenarios": len(document["scenarios"]), "deterministic_repeats": 2,
        "max_startup_ms": round(max(startup_times), 3), "max_tick_ms_both_units": round(max(tick_times), 3),
        "max_reply_bytes": max(sizes), "starter_strategy_checks":args.starter, "predicted_wait_substitutions":substitution_count, "varying_sequences":varying_sequences, "full_game_simulation": False}, sort_keys=True))
    print(f"PASS: {len(document['scenarios'])} public fixtures; mode={'starter strategy' if args.starter else 'protocol + gameplay reporting'}; no full match simulation or score prediction.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
