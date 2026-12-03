import { describe, expect, it } from "vitest";
import {
  Playback,
  damageBetween,
  eventTicks,
  smoothstep,
  tickPosition,
} from "../src/lib/playback";
import type { Replay, ReplayFrame, ReplayUnit } from "../src/types/replay";

function unit(id: number, hp: number, x: number): ReplayUnit {
  return {
    id,
    team_id: 0,
    kind: "STRIDER",
    position: { x, y: 1 },
    hp,
    alive: true,
    immune: false,
  };
}

function frame(tick: number, units: ReplayUnit[]): ReplayFrame {
  return {
    tick,
    units,
    teams: [],
    relays: [],
    wells: [],
    pulses: [],
    seals: [],
    attacks: [],
    defends: [],
    harvests: [],
    zone_radius: null,
    warnings: [],
    corrupt: [],
    drops: [],
  };
}

function replayWith(frames: ReplayFrame[]): Replay {
  return {
    schema_version: 8,
    match_id: "test",
    map: { width: 20, height: 20, walls: [], wells: [], relays: [] },
    frames,
    final_state_hash: "hash",
  };
}

describe("tickPosition", () => {
  it("maps tick 1 to the first frame and the last tick to the last frame", () => {
    expect(tickPosition(1, 5)).toEqual({ index0: 0, index1: 1, frac: 0 });
    expect(tickPosition(5, 5)).toEqual({ index0: 4, index1: 4, frac: 0 });
  });

  it("interpolates between frames and clamps out-of-range ticks", () => {
    expect(tickPosition(2.5, 5)).toEqual({ index0: 1, index1: 2, frac: 0.5 });
    expect(tickPosition(-10, 5)).toEqual({ index0: 0, index1: 1, frac: 0 });
    expect(tickPosition(99, 5)).toEqual({ index0: 4, index1: 4, frac: 0 });
  });

  it("handles a single-frame replay", () => {
    expect(tickPosition(3, 1)).toEqual({ index0: 0, index1: 0, frac: 0 });
  });
});

describe("smoothstep", () => {
  it("stays bounded and symmetric", () => {
    expect(smoothstep(0)).toBe(0);
    expect(smoothstep(1)).toBe(1);
    expect(smoothstep(0.5)).toBeCloseTo(0.5);
    expect(smoothstep(-1)).toBe(0);
    expect(smoothstep(2)).toBe(1);
  });
});

describe("damageBetween", () => {
  it("reports HP loss only for units present in both frames", () => {
    const previous = frame(3, [unit(11, 5, 2), unit(12, 10, 3)]);
    const current = frame(4, [unit(11, 3, 2), unit(12, 10, 4)]);
    const hits = damageBetween(previous, current, 4);
    expect(hits).toHaveLength(1);
    expect(hits[0]).toMatchObject({ unitId: 11, amount: 2, tick: 4 });
  });

  it("ignores missing frames and revives", () => {
    expect(damageBetween(undefined, frame(1, []), 1)).toEqual([]);
    const previous = frame(1, []);
    const current = frame(2, [unit(11, 6, 1)]);
    expect(damageBetween(previous, current, 2)).toEqual([]);
  });
});

describe("eventTicks", () => {
  it("returns sorted numeric ticks", () => {
    expect(eventTicks({ "12": [], "3": [], "40": [] })).toEqual([3, 12, 40]);
  });
});

describe("Playback", () => {
  const replay = replayWith([frame(1, []), frame(2, []), frame(3, [])]);

  it("advances, clamps at the end, and stops", () => {
    const playback = new Playback(replay);
    expect(playback.playing).toBe(true);
    playback.advance(0.1);
    expect(playback.tick).toBeGreaterThan(1);
    const result = playback.advance(10);
    expect(result.finished).toBe(true);
    expect(playback.tick).toBe(3);
    expect(playback.completed).toBe(true);
    expect(playback.playing).toBe(false);
  });

  it("steps and restarts", () => {
    const playback = new Playback(replay, false);
    playback.step(1);
    expect(playback.displayTick).toBe(2);
    playback.step(-5);
    expect(playback.displayTick).toBe(1);
    playback.seek(3);
    expect(playback.completed).toBe(true);
    playback.restart();
    expect(playback.tick).toBe(1);
    expect(playback.playing).toBe(true);
  });
});
