import type { Vec } from "../types/replay";

export interface ArenaDoc {
  name?: string;
  width?: number;
  height?: number;
  grid?: string[];
  terrain?: string[];
  walls?: unknown[];
  relays?: unknown[];
  wells?: unknown[];
  flux_wells?: unknown[];
}

export interface ArenaSpawn {
  team: number;
  unit: "STRIDER" | "BULWARK";
  pos: Vec;
}

export interface ArenaLayout {
  width: number;
  height: number;
  walls: Set<string>;
  relays: Vec[];
  wells: Vec[];
  spawns: ArenaSpawn[];
}

export const pointKey = (point: Vec): string => `${point.x},${point.y}`;

function readPoint(value: unknown): Vec | null {
  if (Array.isArray(value) && value.length >= 2) {
    const [x, y] = value;
    if (Number.isFinite(x) && Number.isFinite(y)) return { x: Number(x), y: Number(y) };
    return null;
  }
  if (value && typeof value === "object") {
    const record = value as Record<string, unknown>;
    const nested = record.position ?? record.coordinates ?? record.pos;
    if (nested !== undefined) return readPoint(nested);
    if (typeof record.x === "number" && typeof record.y === "number") {
      return { x: record.x, y: record.y };
    }
  }
  return null;
}

function readPoints(values: unknown): Vec[] {
  if (!Array.isArray(values)) return [];
  const seen = new Set<string>();
  const points: Vec[] = [];
  for (const value of values) {
    const point = readPoint(value);
    if (!point) continue;
    const key = pointKey(point);
    if (seen.has(key)) continue;
    seen.add(key);
    points.push(point);
  }
  return points;
}

export function parseArena(doc: ArenaDoc): ArenaLayout {
  const rows = doc.grid ?? doc.terrain ?? [];
  const height = doc.height ?? (rows.length || 20);
  const width = doc.width ?? (rows[0]?.length || 20);

  const walls = new Set<string>();
  let relays: Vec[] = [];
  let wells: Vec[] = [];
  const spawns: ArenaSpawn[] = [];

  rows.forEach((row, y) => {
    Array.from(row).forEach((char, x) => {
      const point = { x, y };
      if (char === "#") {
        walls.add(pointKey(point));
      } else if (char === "R") {
        relays.push(point);
      } else if (char === "W") {
        wells.push(point);
      } else if (char >= "0" && char <= "3") {
        spawns.push({ team: Number(char), unit: "STRIDER", pos: point });
      } else if (char >= "a" && char <= "d") {
        spawns.push({ team: char.charCodeAt(0) - 97, unit: "BULWARK", pos: point });
      }
    });
  });

  for (const wall of readPoints(doc.walls)) walls.add(pointKey(wall));
  if (doc.relays !== undefined) relays = readPoints(doc.relays);
  if (doc.wells !== undefined || doc.flux_wells !== undefined) {
    wells = readPoints(doc.wells ?? doc.flux_wells);
  }

  return { width, height, walls, relays, wells, spawns };
}

const cache = new Map<string, ArenaLayout>();

export async function fetchArenaLayout(id: string): Promise<ArenaLayout> {
  const cached = cache.get(id);
  if (cached) return cached;
  const response = await fetch(`/arenas/${encodeURIComponent(id)}.json`);
  if (!response.ok) throw new Error(`Arena not found: ${id}`);
  const doc = (await response.json()) as ArenaDoc;
  const layout = parseArena(doc);
  cache.set(id, layout);
  return layout;
}
