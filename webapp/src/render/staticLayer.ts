import type { ReplayMap, Vec } from "../types/replay";
import {
  ART,
  GRID,
  type Metrics,
  paintSprite,
  pixelEllipse,
  pixelRect,
  pixelRing,
  snapArt,
} from "./pixel";
import { hash2 } from "./util";

export interface StaticInfo {
  canvas: HTMLCanvasElement;
  torches: Vec[];
  metrics: Metrics;
}

const PX = 1 / ART;

const FLOOR_TONES = ["#2b2219", "#30261c", "#352a1f", "#392d21"];
const FLOOR_JOINT = "#191209";
const FLOOR_HI = "#473828";
const FLOOR_LOW = "#211a12";
const GRASS = ["#37522f", "#4a6b3c"];
const BLOOD = "#5a1d19";
const WALL_TONES = ["#3a3025", "#413628", "#473a2c"];
const WALL_HI = "#6b5842";
const WALL_FACE = "#1e1811";
const WALL_EDGE = "#090605";
const WALL_SEAM = "#2b2219";
const MOSS = ["#3b5733", "#4f7040"];

const PAL = {
  outline: "#0a0705",
  wood: "#563721",
  woodHi: "#7b5430",
  woodLo: "#3a2515",
  iron: "#3b3f45",
  ironHi: "#6a717a",
  stone: "#5b5449",
  stoneHi: "#857a66",
  gold: "#c99a3f",
  goldHi: "#f0d189",
  goldLo: "#7c5a1e",
  bone: "#c9b894",
  boneLo: "#8c7d61",
  red: "#963a32",
  redHi: "#c15a4c",
  shroom: "#4a6b3c",
};

const BARREL = [
  ".oooo..",
  "oHHHHo.",
  "ohHwhHo",
  "ohhhhho",
  "ohhhhho",
  "oHHHHho",
  ".oooo..",
];
const BARREL_PAL = { o: PAL.outline, h: PAL.wood, H: PAL.woodHi, w: "#9a6c3f" };

const CRATE = [
  ".ooooooo.",
  "oHhhhhhHo",
  "ohHhhhHho",
  "ohhHhHhho",
  "ohhhHhhho",
  "ohhHhHhho",
  "ohHhhhHho",
  "oHhhhhhHo",
  ".ooooooo.",
];
const CRATE_PAL = { o: PAL.outline, h: PAL.wood, H: PAL.woodHi };

const SKULL = [".oooo.", "owwwwo", "owxwxo", "owwwwo", ".o..o."];
const SKULL_PAL = { o: PAL.outline, w: PAL.bone, x: PAL.boneLo };

const MUSHROOM = [".ooo.", "orRro", ".ooo.", "..o..", "..o.."];
const MUSHROOM_PAL = { o: PAL.outline, r: PAL.red, R: PAL.redHi };

const GRASS_TUFT = ["..o.o.", ".omo.o", "ommmom", ".o.o.o"];
const GRASS_PAL = { o: PAL.outline, m: PAL.shroom };

const PEBBLES = [".o..o..", "oHo.oH.", ".o..o.."];
const PEBBLES_PAL = { o: "#2d251b", H: "#4a3d2c" };

function snap(value: number): number {
  return snapArt(value);
}

function drawFloor(
  ctx: CanvasRenderingContext2D,
  walls: Set<string>,
  x: number,
  y: number,
  seed: number,
): void {
  const v = hash2(x, y, seed);
  pixelRect(ctx, FLOOR_TONES[Math.floor(v * FLOOR_TONES.length) % FLOOR_TONES.length], x, y, 1, 1);

  pixelRect(ctx, FLOOR_JOINT, x, y + 8 * PX, 1, PX);
  const jointX = x % 2 === 0 ? 5 : 11;
  pixelRect(ctx, FLOOR_JOINT, x + jointX * PX, y, PX, 8 * PX);
  pixelRect(ctx, FLOOR_JOINT, x + (16 - jointX) * PX, y + 9 * PX, PX, 7 * PX);
  pixelRect(ctx, FLOOR_HI, x, y + 7 * PX, 1, PX * 0.5);

  const speckles = 2 + Math.floor(v * 3);
  for (let i = 0; i < speckles; i += 1) {
    const sx = hash2(x + i * 3, y + 7, seed + 17);
    const sy = hash2(x + 13, y + i * 5, seed + 29);
    const tone = hash2(x + i, y + i, seed + 41) > 0.5 ? FLOOR_HI : FLOOR_LOW;
    pixelRect(ctx, tone, x + Math.floor(sx * 15) * PX, y + Math.floor(sy * 15) * PX, PX, PX);
  }

  if (v > 0.82) {
    let cx = x + 3 * PX;
    let cy = y + 3 * PX;
    pixelRect(ctx, FLOOR_LOW, cx, cy, PX, PX);
    for (let i = 0; i < 4; i += 1) {
      cx += (hash2(i, x, seed) > 0.5 ? 1 : 0) * PX;
      cy += PX;
      pixelRect(ctx, FLOOR_LOW, cx, cy, PX, PX);
    }
  }

  const nearWall =
    walls.has(`${x - 1},${y}`) ||
    walls.has(`${x + 1},${y}`) ||
    walls.has(`${x},${y - 1}`) ||
    walls.has(`${x},${y + 1}`);
  if (nearWall && v > 0.52) {
    const dots = 2 + Math.floor(v * 4);
    for (let i = 0; i < dots; i += 1) {
      const gx = hash2(x + i * 2, y + 5, seed + 53);
      const gy = hash2(x + 9, y + i * 2, seed + 59);
      pixelRect(
        ctx,
        GRASS[i % GRASS.length],
        x + Math.floor(gx * 15) * PX,
        y + Math.floor(gy * 15) * PX,
        PX,
        PX,
      );
    }
  }

  if (v > 0.95) {
    pixelEllipse(ctx, BLOOD, x + 0.5, y + 0.6, 4 * PX, 2 * PX);
    pixelRect(ctx, BLOOD, x + 3 * PX, y + 11 * PX, PX, PX);
    pixelRect(ctx, BLOOD, x + 11 * PX, y + 12 * PX, PX, PX);
  }
}

function drawFloorProp(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  v: number,
): void {
  const left = v < 0.5;
  const cx = left ? x + 0.24 : x + 0.76;
  if (v > 0.93) {
    paintSprite(ctx, CRATE, CRATE_PAL, cx, y + 0.94);
  } else if (v > 0.865) {
    paintSprite(ctx, BARREL, BARREL_PAL, cx, y + 0.94);
  } else if (v > 0.83) {
    paintSprite(ctx, SKULL, SKULL_PAL, cx, y + 0.9);
  } else if (v > 0.795) {
    paintSprite(ctx, PEBBLES, PEBBLES_PAL, cx, y + 0.88);
  } else if (v > 0.76) {
    paintSprite(ctx, MUSHROOM, MUSHROOM_PAL, cx, y + 0.88);
  } else if (v > 0.72) {
    paintSprite(ctx, GRASS_TUFT, GRASS_PAL, cx, y + 0.86);
  }
}

function drawWall(
  ctx: CanvasRenderingContext2D,
  walls: Set<string>,
  x: number,
  y: number,
  seed: number,
): void {
  const v = hash2(x, y, seed + 31);
  const tone = WALL_TONES[Math.floor(v * WALL_TONES.length) % WALL_TONES.length];
  pixelRect(ctx, tone, x, y, 1, 1);

  pixelRect(ctx, WALL_SEAM, x, y + 6 * PX, 1, PX);
  const seamA = x % 2 === 0 ? 4 : 10;
  const seamB = x % 2 === 0 ? 11 : 3;
  pixelRect(ctx, WALL_SEAM, x + seamA * PX, y, PX, 6 * PX);
  pixelRect(ctx, WALL_SEAM, x + seamB * PX, y + 7 * PX, PX, 9 * PX);
  pixelRect(ctx, "rgba(255,255,255,0.05)", x, y + 7 * PX, 1, PX * 0.5);

  if (!walls.has(`${x},${y - 1}`)) {
    pixelRect(ctx, WALL_HI, x, y, 1, PX);
    pixelRect(ctx, "rgba(255,255,255,0.06)", x, y + PX, 1, PX * 0.5);
  }
  if (!walls.has(`${x - 1},${y}`)) {
    pixelRect(ctx, "rgba(0,0,0,0.35)", x, y, PX, 1);
    pixelRect(ctx, WALL_EDGE, x, y, PX, 1);
    pixelRect(ctx, "rgba(255,255,255,0.04)", x + PX, y, PX, 1);
  }
  if (!walls.has(`${x + 1},${y}`)) {
    pixelRect(ctx, WALL_EDGE, x + 1 - PX, y, PX, 1);
    pixelRect(ctx, "rgba(0,0,0,0.3)", x + 1 - 2 * PX, y, PX, 1);
  }
  if (!walls.has(`${x},${y + 1}`)) {
    pixelRect(ctx, WALL_FACE, x, y + 13 * PX, 1, 2 * PX);
    pixelRect(ctx, WALL_EDGE, x, y + 15 * PX, 1, PX);
    pixelRect(ctx, "rgba(255,255,255,0.06)", x, y + 13 * PX, 1, PX * 0.5);
    if (v > 0.86) {
      pixelRect(ctx, MOSS[0], x + 2 * PX, y + 13 * PX, 3 * PX, PX);
      pixelRect(ctx, MOSS[1], x + 3 * PX, y + 14 * PX, 2 * PX, PX);
    }
  }
  if (v > 0.78) {
    pixelRect(ctx, "rgba(0,0,0,0.25)", x + 3 * PX, y + 2 * PX, PX, 3 * PX);
    pixelRect(ctx, "rgba(0,0,0,0.25)", x + 4 * PX, y + 3 * PX, PX, PX);
  }
  if (v > 0.88 && walls.has(`${x},${y - 1}`)) {
    pixelRect(ctx, MOSS[1], x + Math.floor(v * 8) * PX, y, PX, 2 * PX);
    pixelRect(ctx, MOSS[0], x + Math.floor(v * 8) * PX, y + 2 * PX, PX, 2 * PX);
  }
}

function drawRelayPlinth(ctx: CanvasRenderingContext2D, x: number, y: number, id: number): void {
  pixelEllipse(ctx, "rgba(0,0,0,0.4)", x + 0.5, y + 0.82, 7 * PX, 2 * PX);
  pixelRect(ctx, "#2c241b", x + 2 * PX, y + 9 * PX, 12 * PX, 5 * PX);
  pixelRect(ctx, "#453829", x + 3 * PX, y + 6 * PX, 10 * PX, 4 * PX);
  pixelRect(ctx, "#5b4a34", x + 3 * PX, y + 6 * PX, 10 * PX, PX);
  pixelRect(ctx, PAL.goldLo, x + 2 * PX, y + 9 * PX, 12 * PX, PX);
  pixelRect(ctx, PAL.goldLo, x + 3 * PX, y + 6 * PX, 10 * PX, PX);
  pixelRect(ctx, PAL.outline, x + 6 * PX, y + 3 * PX, 4 * PX, 4 * PX);
  pixelRect(ctx, "#161008", x + 6 * PX, y + 4 * PX, 4 * PX, 3 * PX);
  pixelRect(ctx, PAL.goldHi, x + 7 * PX, y + 3 * PX, 2 * PX, PX);
  pixelRect(ctx, PAL.gold, x + 1 * PX, y + 10 * PX, PX, PX);
  pixelRect(ctx, PAL.gold, x + 14 * PX, y + 10 * PX, PX, PX);
  ctx.save();
  ctx.font = `700 ${0.15}px Silkscreen, monospace`;
  ctx.textAlign = "center";
  ctx.fillStyle = PAL.goldLo;
  ctx.fillText(`R${id + 1}`, snap(x + 0.5), snap(y + 0.97));
  ctx.restore();
}

function drawWellBasin(ctx: CanvasRenderingContext2D, x: number, y: number): void {
  pixelEllipse(ctx, "rgba(0,0,0,0.42)", x + 0.5, y + 0.72, 8 * PX, 3 * PX);
  pixelEllipse(ctx, "#3a3d40", x + 0.5, y + 0.55, 7 * PX, 6 * PX);
  pixelEllipse(ctx, "#232527", x + 0.5, y + 0.55, 6 * PX, 5 * PX);
  pixelEllipse(ctx, "#1a5a74", x + 0.5, y + 0.56, 4.6 * PX, 3.7 * PX);
  pixelEllipse(ctx, "#2f87a7", x + 0.5, y + 0.57, 3.2 * PX, 2.5 * PX);
  ctx.save();
  pixelRing(ctx, "#5a5e63", x + 0.5, y + 0.55, 7 * PX);
  pixelRing(ctx, "#787d84", x + 0.5, y + 0.53, 7 * PX, { gap: 3 });
  ctx.restore();
  pixelRect(ctx, "#5a5e63", x + 2 * PX, y + 9 * PX, 3 * PX, PX);
  pixelRect(ctx, "#5a5e63", x + 11 * PX, y + 9 * PX, 3 * PX, PX);
}

function drawTorchBracket(ctx: CanvasRenderingContext2D, torch: Vec): void {
  const x = snap(torch.x - PX);
  const y = snap(torch.y + 2 * PX);
  pixelRect(ctx, PAL.iron, x + PX, y, PX, 3 * PX);
  pixelRect(ctx, PAL.ironHi, x, y + PX, 3 * PX, PX);
  pixelRect(ctx, PAL.iron, x + PX, y + 4 * PX, PX, PX);
  pixelRect(ctx, PAL.woodLo, x + PX, y - PX, PX, PX);
}

function pickTorches(walls: Set<string>, seed: number): Vec[] {
  const candidates: Vec[] = [];
  for (const key of walls) {
    const [x, y] = key.split(",").map(Number);
    if (walls.has(`${x},${y + 1}`)) continue;
    if (hash2(x, y, seed + 91) < 0.6) continue;
    candidates.push({ x: x + 0.5, y: y + 0.73 });
  }
  candidates.sort((a, b) => hash2(a.x, a.y, seed + 5) - hash2(b.x, b.y, seed + 5));
  const chosen: Vec[] = [];
  for (const torch of candidates) {
    if (chosen.some((other) => Math.abs(other.x - torch.x) + Math.abs(other.y - torch.y) < 4)) continue;
    chosen.push(torch);
    if (chosen.length >= 14) break;
  }
  return chosen;
}

export function buildStaticLayer(map: ReplayMap, metrics: Metrics, seedKey: number): StaticInfo {
  const canvas = document.createElement("canvas");
  canvas.width = metrics.size;
  canvas.height = metrics.size;
  const ctx = canvas.getContext("2d");
  if (!ctx) return { canvas, torches: [], metrics };

  ctx.imageSmoothingEnabled = false;
  ctx.setTransform(metrics.tile, 0, 0, metrics.tile, 0, 0);

  ctx.fillStyle = "#0d0906";
  ctx.fillRect(0, 0, GRID, GRID);

  const walls = new Set(map.walls.map((wall) => `${wall.x},${wall.y}`));
  const relays = new Set(map.relays.map((relay) => `${relay.position.x},${relay.position.y}`));
  const wells = new Set(map.wells.map((well) => `${well.position.x},${well.position.y}`));
  const reserved = new Set([...relays, ...wells]);

  for (let y = 0; y < GRID; y += 1) {
    for (let x = 0; x < GRID; x += 1) {
      const key = `${x},${y}`;
      if (walls.has(key)) continue;
      drawFloor(ctx, walls, x, y, seedKey);
      if (!reserved.has(key)) {
        const v = hash2(x, y, seedKey + 71);
        if (v > 0.72) drawFloorProp(ctx, x, y, v);
      }
    }
  }

  for (const key of walls) {
    const [x, y] = key.split(",").map(Number);
    if (!walls.has(`${x},${y + 1}`)) {
      pixelRect(ctx, "rgba(0,0,0,0.32)", x + PX, y + 1, 14 * PX, 2 * PX);
      pixelRect(ctx, "rgba(0,0,0,0.16)", x + PX, y + 1 + 2 * PX, 14 * PX, 2 * PX);
    }
  }

  for (const key of walls) {
    const [x, y] = key.split(",").map(Number);
    drawWall(ctx, walls, x, y, seedKey);
  }

  const torches = pickTorches(walls, seedKey);
  for (const torch of torches) drawTorchBracket(ctx, torch);

  for (const relay of map.relays) {
    drawRelayPlinth(ctx, relay.position.x, relay.position.y, relay.id);
  }
  for (const well of map.wells) {
    drawWellBasin(ctx, well.position.x, well.position.y);
  }

  const vignette = ctx.createRadialGradient(10, 10, 4.2, 10, 10, 15.5);
  vignette.addColorStop(0, "rgba(0,0,0,0)");
  vignette.addColorStop(0.58, "rgba(0,0,0,0.16)");
  vignette.addColorStop(0.85, "rgba(0,0,0,0.42)");
  vignette.addColorStop(1, "rgba(0,0,0,0.7)");
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, GRID, GRID);

  ctx.fillStyle = "rgba(0,0,0,0.55)";
  ctx.fillRect(0, 0, GRID, 2 * PX);
  ctx.fillRect(0, GRID - 2 * PX, GRID, 2 * PX);
  ctx.fillRect(0, 0, 2 * PX, GRID);
  ctx.fillRect(GRID - 2 * PX, 0, 2 * PX, GRID);
  ctx.fillStyle = "rgba(215,168,74,0.16)";
  ctx.fillRect(2 * PX, 2 * PX, GRID - 4 * PX, PX);
  ctx.fillRect(2 * PX, GRID - 3 * PX, GRID - 4 * PX, PX);
  ctx.fillRect(2 * PX, 2 * PX, PX, GRID - 4 * PX);
  ctx.fillRect(GRID - 3 * PX, 2 * PX, PX, GRID - 4 * PX);

  return { canvas, torches, metrics };
}
