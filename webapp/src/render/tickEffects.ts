import { SEAT_COLORS } from "../data/theme";
import { damageBetween, eventsAtTick } from "../lib/playback";
import type { MatchEvent } from "../types/api";
import type { Replay } from "../types/replay";
import type { Effects } from "./particles";

function teamColor(team: number | null | undefined): string {
  if (team === null || team === undefined) return "#9b6fe0";
  return SEAT_COLORS[team % SEAT_COLORS.length];
}

function deathLabel(cause: string | undefined): string {
  if (cause === "PULSE") return "BURNED";
  if (cause === "ZONE") return "CONSUMED";
  if (cause === "HUNTER") return "SLAIN";
  return "SLAIN";
}

export function spawnTickEffects(
  effects: Effects,
  replay: Replay,
  eventsByTick: Record<string, MatchEvent[]>,
  tick: number,
): number {
  const frame = replay.frames[tick - 1];
  if (!frame) return 0;
  const previous = replay.frames[tick - 2];
  let shake = 0;

  for (const [ax, ay, gx, gy, team] of frame.attacks) {
    effects.slash(ax + 0.5, ay + 0.5, gx + 0.5, gy + 0.5, teamColor(team));
  }

  for (const hit of damageBetween(previous, frame, tick)) {
    effects.text(hit.position.x + 0.5, hit.position.y + 0.2, `-${hit.amount}`, teamColor(hit.teamId), 0.26);
  }

  const oldPulses = new Set((previous?.pulses ?? []).map((pulse) => `${pulse.center.x},${pulse.center.y}`));
  for (const pulse of frame.pulses) {
    if (oldPulses.has(`${pulse.center.x},${pulse.center.y}`)) continue;
    effects.shockwave(pulse.center.x + 0.5, pulse.center.y + 0.5, "#e05a56");
    shake = Math.max(shake, 1);
  }

  const oldSeals = new Set(
    (previous?.seals ?? []).flatMap((group) => group.positions.map((pos) => `${pos.x},${pos.y}`)),
  );
  for (const group of frame.seals) {
    for (const pos of group.positions) {
      if (oldSeals.has(`${pos.x},${pos.y}`)) continue;
      effects.rune(pos.x + 0.5, pos.y + 0.5, "#9b6fe0");
    }
  }

  const relayPositions = new Map(frame.relays.map((relay) => [relay.id, relay.position]));
  const unitPositions = new Map(frame.units.map((unit) => [unit.id, unit.position]));

  for (const event of eventsAtTick(eventsByTick, tick)) {
    if (event.type === "DEATH") {
      const unitPos = event.unit != null ? unitPositions.get(event.unit) : undefined;
      const pos = event.pos ?? (unitPos ? [unitPos.x, unitPos.y] : undefined);
      if (pos) {
        const color = teamColor(event.team);
        effects.ash(pos[0] + 0.5, pos[1] + 0.5, color);
        effects.text(pos[0] + 0.5, pos[1] - 0.05, deathLabel(event.cause), color, 0.24);
      }
    } else if (event.type === "REVIVE") {
      const pos = event.unit != null ? unitPositions.get(event.unit) : undefined;
      if (pos) {
        effects.ring(pos.x + 0.5, pos.y + 0.5, "#4fbf8b", 1.2, 0.7);
        effects.text(pos.x + 0.5, pos.y - 0.1, "RISE", "#8fe6bd", 0.24);
      }
    } else if (event.type === "CAPTURE") {
      const relayId = event.relay ?? event.relay_id;
      const relayPos = relayId != null ? relayPositions.get(relayId) : undefined;
      if (relayPos) {
        const color = teamColor(event.team);
        effects.ring(relayPos.x + 0.5, relayPos.y + 0.5, color, 1.4, 0.65);
        for (const unit of frame.units) {
          if (unit.team_id !== event.team) continue;
          effects.beam(relayPos.x + 0.5, relayPos.y + 0.5, unit.position.x + 0.5, unit.position.y + 0.5, color);
        }
        effects.text(relayPos.x + 0.5, relayPos.y - 0.2, "CLAIMED", color, 0.24);
      }
    } else if (event.type === "CAPTURE_CLASH") {
      const relayId = event.relay ?? event.relay_id;
      const relayPos = relayId != null ? relayPositions.get(relayId) : undefined;
      if (relayPos) {
        effects.ring(relayPos.x + 0.5, relayPos.y + 0.5, "#d9c9a3", 1.1, 0.5);
        effects.text(relayPos.x + 0.5, relayPos.y - 0.2, "CLASH", "#d9c9a3", 0.22);
      }
    } else if (event.type === "HUNTER_SPAWN") {
      if (event.pos) {
        effects.portal(event.pos[0] + 0.5, event.pos[1] + 0.5, "#9b6fe0");
        effects.text(event.pos[0] + 0.5, event.pos[1] - 0.2, "WARDEN", "#c4a7f5", 0.22);
      }
    } else if (event.type === "WARDEN") {
      if (event.tiles) {
        const color = event.kind === "PULSE" ? "#e05a56" : "#9b6fe0";
        for (const [x, y] of event.tiles) effects.rune(x + 0.5, y + 0.5, color);
      }
    } else if (event.type === "ELIMINATED") {
      effects.text(10, 9.7, "TEAM FALLEN", teamColor(event.team), 0.3);
      shake = Math.max(shake, 0.8);
    }
  }

  return shake;
}
