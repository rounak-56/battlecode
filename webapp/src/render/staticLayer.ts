import { DUNGEON } from "../data/theme";
import type { ReplayMap, Vec } from "../types/replay";
import { hash2, polygonPath } from "./util";

export interface StaticInfo {
  canvas: HTMLCanvasElement;
  torches: Vec[];
  sizePx: number;
}

const GRID = 20;

function floorColor(variation: number): string {
  if (variation < 0.24) return "#13151b";
  if (variation < 0.52) return "#15181f";
  if (variation < 0.78) return "#171a21";
  return "#191c22";
}

function drawFloor(ctx: CanvasRenderingContext2D, walls: Set<string>, x: number, y: number, seed: number): void {
  const v = hash2(x, y, seed);
  ctx.fillStyle = floorColor(v);
  ctx.fillRect(x + 0.015, y + 0.015, 0.97, 0.97);

  ctx.strokeStyle = "rgba(255,255,255,0.035)";
  ctx.lineWidth = 0.012;
  ctx.strokeRect(x + 0.035, y + 0.035, 0.93, 0.93);

  if (v > 0.82) {
    ctx.strokeStyle = "rgba(0,0,0,0.35)";
    ctx.lineWidth = 0.014;
    ctx.beginPath();
    ctx.moveTo(x + 0.18, y + 0.16);
    ctx.lineTo(x + 0.42, y + 0.34);
    ctx.lineTo(x + 0.36, y + 0.57);
    ctx.lineTo(x + 0.6, y + 0.72);
    ctx.stroke();
  }

  const nearWall =
    walls.has(`${x - 1},${y}`) || walls.has(`${x + 1},${y}`) || walls.has(`${x},${y - 1}`) || walls.has(`${x},${y + 1}`);
  if (nearWall && v > 0.6) {
    ctx.fillStyle = "rgba(74, 112, 76, 0.16)";
    const dots = 2 + Math.floor(v * 3);
    for (let i = 0; i < dots; i += 1) {
      const dx = hash2(x + i, y, seed + 7) * 0.8 + 0.08;
      const dy = hash2(x, y + i, seed + 11) * 0.8 + 0.08;
      ctx.fillRect(x + dx, y + dy, 0.045, 0.045);
    }
  }

  if (v > 0.94) {
    ctx.fillStyle = "rgba(120, 40, 38, 0.12)";
    ctx.beginPath();
    ctx.ellipse(x + 0.5, y + 0.56, 0.18, 0.1, 0.4, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawWallBase(ctx: CanvasRenderingContext2D, x: number, y: number): void {
  ctx.fillStyle = "#0b0d11";
  ctx.fillRect(x + 0.02, y + 0.04, 0.98, 0.99);
}

function drawWallTop(ctx: CanvasRenderingContext2D, x: number, y: number, seed: number): void {
  const v = hash2(x, y, seed + 31);
  ctx.fillStyle = v > 0.5 ? "#2a2f3a" : "#262b34";
  ctx.fillRect(x + 0.05, y - 0.11, 0.9, 0.86);

  ctx.fillStyle = "rgba(255,255,255,0.06)";
  ctx.fillRect(x + 0.05, y - 0.11, 0.9, 0.07);

  ctx.strokeStyle = "rgba(0,0,0,0.5)";
  ctx.lineWidth = 0.02;
  ctx.strokeRect(x + 0.05, y - 0.11, 0.9, 0.86);

  ctx.strokeStyle = "rgba(0,0,0,0.28)";
  ctx.lineWidth = 0.014;
  ctx.beginPath();
  ctx.moveTo(x + 0.08, y + 0.24);
  ctx.lineTo(x + 0.92, y + 0.24);
  if (v > 0.55) {
    ctx.moveTo(x + 0.5, y - 0.09);
    ctx.lineTo(x + 0.5, y + 0.24);
    ctx.moveTo(x + 0.24, y + 0.24);
    ctx.lineTo(x + 0.24, y + 0.72);
  }
  ctx.stroke();

  if (v > 0.8) {
    ctx.strokeStyle = "rgba(0,0,0,0.45)";
    ctx.beginPath();
    ctx.moveTo(x + 0.2, y - 0.08);
    ctx.lineTo(x + 0.34, y + 0.16);
    ctx.lineTo(x + 0.3, y + 0.4);
    ctx.stroke();
  }
}

function drawRelayPlinth(ctx: CanvasRenderingContext2D, x: number, y: number): void {
  ctx.fillStyle = "#1a1d24";
  ctx.beginPath();
  ctx.arc(x + 0.5, y + 0.54, 0.4, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "rgba(215,178,106,0.35)";
  ctx.lineWidth = 0.025;
  ctx.beginPath();
  ctx.arc(x + 0.5, y + 0.54, 0.32, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = "rgba(215,178,106,0.2)";
  ctx.lineWidth = 0.016;
  polygonPath(ctx, [
    [x + 0.5, y + 0.24],
    [x + 0.76, y + 0.54],
    [x + 0.5, y + 0.84],
    [x + 0.24, y + 0.54],
  ]);
  ctx.stroke();
}

function drawWellRing(ctx: CanvasRenderingContext2D, x: number, y: number): void {
  ctx.fillStyle = "#101319";
  ctx.beginPath();
  ctx.arc(x + 0.5, y + 0.52, 0.36, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "#2b313c";
  ctx.lineWidth = 0.09;
  ctx.beginPath();
  ctx.arc(x + 0.5, y + 0.52, 0.36, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = "#3a4150";
  ctx.lineWidth = 0.02;
  ctx.beginPath();
  for (let i = -1; i <= 1; i += 1) {
    ctx.moveTo(x + 0.26, y + 0.52 + i * 0.12);
    ctx.lineTo(x + 0.74, y + 0.52 + i * 0.12);
  }
  ctx.stroke();
}

function pickTorches(walls: Set<string>, seed: number): Vec[] {
  const candidates: Vec[] = [];
  for (const key of walls) {
    const [x, y] = key.split(",").map(Number);
    const hasFloorBelow = !walls.has(`${x},${y + 1}`);
    if (!hasFloorBelow) continue;
    if (hash2(x, y, seed + 91) < 0.62) continue;
    candidates.push({ x: x + 0.5, y: y + 0.42 });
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

export function buildStaticLayer(map: ReplayMap, sizePx: number, seedKey: number): StaticInfo {
  const canvas = document.createElement("canvas");
  canvas.width = sizePx;
  canvas.height = sizePx;
  const ctx = canvas.getContext("2d");
  if (!ctx) return { canvas, torches: [], sizePx };

  const scale = sizePx / GRID;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);

  ctx.fillStyle = DUNGEON.grout;
  ctx.fillRect(0, 0, GRID, GRID);

  const walls = new Set(map.walls.map((wall) => `${wall.x},${wall.y}`));
  const relays = new Set(map.relays.map((relay) => `${relay.position.x},${relay.position.y}`));
  const wells = new Set(map.wells.map((well) => `${well.position.x},${well.position.y}`));

  for (let y = 0; y < GRID; y += 1) {
    for (let x = 0; x < GRID; x += 1) {
      if (walls.has(`${x},${y}`)) continue;
      drawFloor(ctx, walls, x, y, seedKey);
    }
  }

  for (const key of walls) {
    const [x, y] = key.split(",").map(Number);
    drawWallBase(ctx, x, y);
  }
  for (const key of walls) {
    const [x, y] = key.split(",").map(Number);
    drawWallTop(ctx, x, y, seedKey);
  }

  for (const key of relays) {
    const [x, y] = key.split(",").map(Number);
    drawRelayPlinth(ctx, x, y);
  }
  for (const key of wells) {
    const [x, y] = key.split(",").map(Number);
    drawWellRing(ctx, x, y);
  }

  const torches = pickTorches(walls, seedKey);
  for (const torch of torches) {
    ctx.save();
    ctx.translate(torch.x, torch.y);
    ctx.fillStyle = "#3a2a1a";
    ctx.fillRect(-0.07, -0.02, 0.14, 0.2);
    ctx.fillStyle = "#e0a84f";
    ctx.beginPath();
    ctx.ellipse(0, -0.06, 0.05, 0.09, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  const vignette = ctx.createRadialGradient(10, 10, 4.5, 10, 10, 15.5);
  vignette.addColorStop(0, "rgba(0,0,0,0)");
  vignette.addColorStop(0.62, "rgba(0,0,0,0.2)");
  vignette.addColorStop(1, "rgba(0,0,0,0.66)");
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, GRID, GRID);

  ctx.strokeStyle = "rgba(217,201,163,0.16)";
  ctx.lineWidth = 0.05;
  ctx.strokeRect(0.04, 0.04, GRID - 0.08, GRID - 0.08);

  return { canvas, torches, sizePx };
}
