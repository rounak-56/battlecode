import type { HitMarker, MatchEvent } from "../types/api";
import type { Replay, ReplayFrame, ReplayUnit } from "../types/replay";

export const BASE_TICKS_PER_SECOND = 8;

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function smoothstep(value: number): number {
  const x = clamp(value, 0, 1);
  return x * x * (3 - 2 * x);
}

export interface TickPosition {
  index0: number;
  index1: number;
  frac: number;
}

export function tickPosition(tick: number, total: number): TickPosition {
  if (total <= 1) return { index0: 0, index1: 0, frac: 0 };
  const pos = clamp(tick, 1, total) - 1;
  const index0 = Math.floor(pos);
  const index1 = Math.min(index0 + 1, total - 1);
  return { index0, index1, frac: pos - index0 };
}

export function unitMap(frame: ReplayFrame | undefined): Map<number, ReplayUnit> {
  const map = new Map<number, ReplayUnit>();
  if (!frame) return map;
  for (const unit of frame.units) map.set(unit.id, unit);
  return map;
}

export function damageBetween(
  previous: ReplayFrame | undefined,
  current: ReplayFrame | undefined,
  tick: number,
): HitMarker[] {
  if (!previous || !current) return [];
  const before = unitMap(previous);
  const hits: HitMarker[] = [];
  for (const unit of current.units) {
    const prior = before.get(unit.id);
    if (!prior) continue;
    const amount = prior.hp - unit.hp;
    if (amount <= 0) continue;
    hits.push({
      tick,
      unitId: unit.id,
      teamId: unit.team_id,
      amount,
      position: unit.position,
      kind: unit.kind,
    });
  }
  return hits;
}

export function eventTicks(eventsByTick: Record<string, MatchEvent[]>): number[] {
  return Object.keys(eventsByTick)
    .map(Number)
    .filter((tick) => Number.isFinite(tick))
    .sort((a, b) => a - b);
}

export function eventsAtTick(
  eventsByTick: Record<string, MatchEvent[]>,
  tick: number,
): MatchEvent[] {
  return eventsByTick[String(tick)] ?? [];
}

export class Playback {
  readonly replay: Replay;
  tick = 1;
  playing = false;
  speed = 1;
  completed = false;

  constructor(replay: Replay, autoplay = true) {
    this.replay = replay;
    this.playing = autoplay;
  }

  get totalTicks(): number {
    return Math.max(1, this.replay.frames.length);
  }

  get displayTick(): number {
    return clamp(Math.round(this.tick), 1, this.totalTicks);
  }

  get progress(): number {
    return this.totalTicks <= 1 ? 0 : (clamp(this.tick, 1, this.totalTicks) - 1) / (this.totalTicks - 1);
  }

  play(): void {
    if (this.tick >= this.totalTicks) this.restart();
    this.playing = true;
    this.completed = false;
  }

  pause(): void {
    this.playing = false;
  }

  toggle(): void {
    if (this.playing) this.pause();
    else this.play();
  }

  seek(tick: number): void {
    this.tick = clamp(tick, 1, this.totalTicks);
    this.completed = false;
    if (this.tick >= this.totalTicks) {
      this.tick = this.totalTicks;
      this.completed = true;
    }
  }

  step(delta: number): void {
    this.playing = false;
    this.seek(Math.round(this.tick) + delta);
  }

  restart(): void {
    this.tick = 1;
    this.completed = false;
    this.playing = true;
  }

  advance(dtSeconds: number): { tick: number; finished: boolean } {
    if (!this.playing) return { tick: this.tick, finished: false };
    this.tick += dtSeconds * BASE_TICKS_PER_SECOND * this.speed;
    if (this.tick >= this.totalTicks) {
      this.tick = this.totalTicks;
      this.playing = false;
      this.completed = true;
      return { tick: this.tick, finished: true };
    }
    return { tick: this.tick, finished: false };
  }
}
