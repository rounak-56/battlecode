import { DUNGEON, SEAT_COLORS, withAlpha } from "../data/theme";
import { smoothstep, tickPosition } from "../lib/playback";
import type { Replay, ReplayFrame, ReplayRelay, ReplayUnit, Vec } from "../types/replay";
import { lerp as lerpValue, polygonPath, roundedRectPath } from "./util";

const GRID = 20;
const CENTER = GRID / 2;
const MAX_HP: Record<string, number> = { STRIDER: 6, BULWARK: 10, HUNTER: 4 };

export interface DynamicOptions {
  time: number;
  reducedMotion: boolean;
  torches: Vec[];
}

function teamColor(team: number | null | undefined): string {
  if (team === null || team === undefined) return DUNGEON.arcane;
  return SEAT_COLORS[team % SEAT_COLORS.length];
}

function drawZone(ctx: CanvasRenderingContext2D, radius: number, time: number, reduced: boolean): void {
  const r = Math.max(0.4, radius);
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, GRID, GRID);
  ctx.arc(CENTER, CENTER, r, 0, Math.PI * 2, true);
  ctx.fillStyle = "rgba(122,20,24,0.11)";
  ctx.fill("evenodd");

  ctx.strokeStyle = "rgba(255,118,106,0.22)";
  ctx.lineWidth = 0.2;
  ctx.beginPath();
  ctx.arc(CENTER, CENTER, r, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = "rgba(224,90,86,0.6)";
  ctx.lineWidth = 0.06;
  ctx.setLineDash([0.34, 0.22]);
  ctx.lineDashOffset = reduced ? 0 : -time * 0.45;
  ctx.beginPath();
  ctx.arc(CENTER, CENTER, r, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

function drawWarnings(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const warning of frame.warnings) {
    if (warning.tiles.length === 0) continue;
    const color =
      warning.kind === "PULSE" ? "#e05a56" : warning.kind === "CORRUPT" ? "#d7b26a" : "#9b6fe0";
    const pulse = reduced ? 0.5 : 0.3 + 0.22 * Math.sin(time * 5.4 + warning.starts * 0.7);
    ctx.save();
    ctx.fillStyle = withAlpha(color, 0.06 + pulse * 0.09);
    ctx.strokeStyle = withAlpha(color, 0.4 + pulse * 0.25);
    ctx.lineWidth = 0.014;
    ctx.setLineDash([0.1, 0.08]);
    for (const [x, y] of warning.tiles) {
      ctx.fillRect(x + 0.03, y + 0.03, 0.94, 0.94);
      ctx.strokeRect(x + 0.06, y + 0.06, 0.88, 0.88);
    }
    ctx.setLineDash([]);
    ctx.restore();
  }
}

function drawPulses(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const pulse of frame.pulses) {
    const cx = pulse.center.x + 0.5;
    const cy = pulse.center.y + 0.5;
    ctx.save();
    ctx.fillStyle = "rgba(224,90,86,0.15)";
    ctx.fillRect(cx - 1.5, cy - 1.5, 3, 3);
    ctx.strokeStyle = "rgba(255,140,128,0.5)";
    ctx.lineWidth = 0.03;
    ctx.strokeRect(cx - 1.5, cy - 1.5, 3, 3);
    ctx.setLineDash([0.2, 0.14]);
    ctx.lineDashOffset = reduced ? 0 : time * 0.6;
    ctx.lineWidth = 0.05;
    ctx.beginPath();
    ctx.arc(cx, cy, 0.52 + (reduced ? 0 : Math.sin(time * 7) * 0.05), 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }
}

function drawSeals(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const group of frame.seals) {
    for (const pos of group.positions) {
      const x = pos.x + 0.5;
      const y = pos.y + 0.5;
      ctx.save();
      ctx.fillStyle = "rgba(155,111,224,0.14)";
      ctx.fillRect(x - 0.5, y - 0.5, 1, 1);
      ctx.strokeStyle = "rgba(170,130,235,0.55)";
      ctx.lineWidth = 0.03;
      ctx.strokeRect(x - 0.44, y - 0.44, 0.88, 0.88);
      ctx.globalAlpha = reduced ? 0.7 : 0.55 + 0.3 * Math.sin(time * 6 + pos.x + pos.y);
      ctx.beginPath();
      ctx.moveTo(x - 0.24, y - 0.24);
      ctx.lineTo(x + 0.24, y + 0.24);
      ctx.moveTo(x + 0.24, y - 0.24);
      ctx.lineTo(x - 0.24, y + 0.24);
      ctx.stroke();
      ctx.restore();
    }
  }
}

function drawDrops(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const [dx, dy, amount] of frame.drops) {
    const x = dx + 0.5;
    const y = dy + 0.5;
    const bob = reduced ? 0 : Math.sin(time * 4 + dx) * 0.04;
    ctx.save();
    ctx.fillStyle = "rgba(224,168,79,0.22)";
    ctx.beginPath();
    ctx.arc(x, y + bob, 0.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#f0c66b";
    polygonPath(ctx, [
      [x, y - 0.11 + bob],
      [x + 0.09, y + bob],
      [x, y + 0.11 + bob],
      [x - 0.09, y + bob],
    ]);
    ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,0.6)";
    ctx.fillRect(x - 0.02, y - 0.05 + bob, 0.04, 0.04);
    if (amount > 1) {
      ctx.font = "700 0.2px Silkscreen, monospace";
      ctx.textAlign = "center";
      ctx.fillStyle = "rgba(255,231,180,0.85)";
      ctx.fillText(`+${amount}`, x, y - 0.2 + bob);
    }
    ctx.restore();
  }
}

function drawWells(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const well of frame.wells) {
    const x = well.position.x + 0.5;
    const y = well.position.y + 0.5;
    if (!well.charged) {
      ctx.save();
      ctx.fillStyle = "rgba(0,0,0,0.35)";
      ctx.beginPath();
      ctx.arc(x, y, 0.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      continue;
    }
    const pulse = reduced ? 0.5 : 0.5 + 0.5 * Math.sin(time * 3.6 + well.id);
    const glow = ctx.createRadialGradient(x, y, 0.02, x, y, 0.9);
    glow.addColorStop(0, `rgba(120,190,240,${0.4 + pulse * 0.2})`);
    glow.addColorStop(0.45, "rgba(88,150,205,0.16)");
    glow.addColorStop(1, "rgba(60,110,160,0)");
    ctx.save();
    ctx.fillStyle = glow;
    ctx.fillRect(x - 1, y - 1, 2, 2);
    ctx.fillStyle = "#9ed4f7";
    ctx.beginPath();
    ctx.arc(x, y, 0.1 + pulse * 0.02, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
}

function drawRelay(
  ctx: CanvasRenderingContext2D,
  relay: ReplayRelay,
  corrupted: boolean,
  time: number,
  reduced: boolean,
): void {
  const x = relay.position.x + 0.5;
  const y = relay.position.y + 0.5;
  const owner = relay.owner_team_id;
  const color = owner === null ? "#5d6470" : teamColor(owner);

  ctx.save();
  if (owner !== null) {
    const glow = ctx.createRadialGradient(x, y, 0.05, x, y, 0.95);
    glow.addColorStop(0, withAlpha(color, reduced ? 0.3 : 0.24 + 0.1 * Math.sin(time * 3 + relay.id)));
    glow.addColorStop(1, withAlpha(color, 0));
    ctx.fillStyle = glow;
    ctx.fillRect(x - 1, y - 1, 2, 2);
  }

  ctx.fillStyle = withAlpha(color, 0.9);
  polygonPath(ctx, [
    [x, y - 0.26],
    [x + 0.19, y],
    [x, y + 0.26],
    [x - 0.19, y],
  ]);
  ctx.fill();
  ctx.strokeStyle = "rgba(8,9,12,0.6)";
  ctx.lineWidth = 0.025;
  ctx.stroke();
  ctx.fillStyle = "rgba(255,255,255,0.55)";
  polygonPath(ctx, [
    [x, y - 0.16],
    [x + 0.07, y - 0.02],
    [x, y + 0.06],
    [x - 0.07, y - 0.02],
  ]);
  ctx.fill();

  if (corrupted) {
    ctx.strokeStyle = "rgba(160,120,225,0.85)";
    ctx.lineWidth = 0.035;
    ctx.setLineDash([0.08, 0.07]);
    ctx.lineDashOffset = reduced ? 0 : -time * 0.8;
    ctx.beginPath();
    ctx.arc(x, y, 0.36, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "rgba(190,150,245,0.28)";
    ctx.fillRect(x - 0.3, y - 0.3, 0.6, 0.6);
    ctx.fillStyle = "rgba(220,190,255,0.85)";
    ctx.fillRect(x - 0.22, y - 0.04, 0.2, 0.02);
  }
  ctx.restore();
}

function drawTorchGlow(ctx: CanvasRenderingContext2D, torch: Vec, time: number, reduced: boolean): void {
  const flicker = reduced ? 0.85 : 0.72 + 0.2 * Math.sin(time * 8.5 + torch.x * 2.1) + 0.08 * Math.sin(time * 21);
  const glow = ctx.createRadialGradient(torch.x, torch.y, 0.05, torch.x, torch.y, 1.7);
  glow.addColorStop(0, `rgba(232,168,79,${0.16 * flicker})`);
  glow.addColorStop(0.5, `rgba(210,130,50,${0.07 * flicker})`);
  glow.addColorStop(1, "rgba(160,80,20,0)");
  ctx.save();
  ctx.fillStyle = glow;
  ctx.fillRect(torch.x - 1.7, torch.y - 1.7, 3.4, 3.4);
  ctx.fillStyle = `rgba(255,214,140,${0.75 * flicker})`;
  ctx.beginPath();
  ctx.ellipse(torch.x, torch.y - 0.07, 0.045, 0.08, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawUnitRing(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  color: string,
  kind: string,
): void {
  ctx.save();
  ctx.strokeStyle = withAlpha(color, 0.75);
  ctx.lineWidth = 0.028;
  ctx.beginPath();
  ctx.ellipse(x, y + 0.26, kind === "BULWARK" ? 0.32 : 0.28, 0.11, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = withAlpha(color, 0.14);
  ctx.fill();
  ctx.restore();
}

function drawStrider(ctx: CanvasRenderingContext2D, x: number, y: number, color: string, bob: number): void {
  ctx.save();
  ctx.translate(x, y + bob);
  ctx.fillStyle = "#11141a";
  ctx.strokeStyle = color;
  ctx.lineWidth = 0.026;
  polygonPath(ctx, [
    [0, -0.3],
    [-0.21, 0.16],
    [-0.06, 0.1],
    [0, 0.2],
    [0.06, 0.1],
    [0.21, 0.16],
  ]);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = "#0b0e13";
  ctx.beginPath();
  ctx.arc(0, -0.15, 0.105, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = withAlpha(color, 0.9);
  ctx.lineWidth = 0.022;
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.fillRect(-0.055, -0.18, 0.035, 0.02);
  ctx.fillRect(0.02, -0.18, 0.035, 0.02);
  ctx.strokeStyle = "#c9cfd8";
  ctx.lineWidth = 0.018;
  ctx.beginPath();
  ctx.moveTo(0.16, 0.06);
  ctx.lineTo(0.3, -0.06);
  ctx.stroke();
  ctx.restore();
}

function drawBulwark(ctx: CanvasRenderingContext2D, x: number, y: number, color: string, bob: number): void {
  ctx.save();
  ctx.translate(x, y + bob);
  ctx.fillStyle = "#141821";
  ctx.strokeStyle = color;
  ctx.lineWidth = 0.03;
  roundedRectPath(ctx, -0.17, -0.24, 0.34, 0.46, 0.07);
  ctx.fill();
  ctx.stroke();
  ctx.strokeStyle = withAlpha(color, 0.55);
  ctx.lineWidth = 0.018;
  ctx.beginPath();
  ctx.moveTo(-0.17, -0.04);
  ctx.lineTo(0.17, -0.04);
  ctx.stroke();
  ctx.fillStyle = "#0b0e13";
  ctx.fillRect(-0.09, -0.2, 0.18, 0.055);
  ctx.fillStyle = color;
  ctx.fillRect(-0.055, -0.185, 0.11, 0.018);
  ctx.fillStyle = withAlpha(color, 0.38);
  ctx.strokeStyle = "#b9c1cc";
  ctx.lineWidth = 0.022;
  ctx.beginPath();
  ctx.moveTo(-0.23, -0.1);
  ctx.lineTo(-0.28, 0.02);
  ctx.lineTo(-0.23, 0.2);
  ctx.lineTo(-0.14, 0.12);
  ctx.lineTo(-0.14, -0.02);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function drawHunter(ctx: CanvasRenderingContext2D, x: number, y: number, color: string, bob: number): void {
  ctx.save();
  ctx.translate(x, y + bob);
  const aura = ctx.createRadialGradient(0, 0, 0.02, 0, 0, 0.55);
  aura.addColorStop(0, withAlpha(color, 0.28));
  aura.addColorStop(1, withAlpha(color, 0));
  ctx.fillStyle = aura;
  ctx.fillRect(-0.55, -0.55, 1.1, 1.1);
  ctx.fillStyle = "#170f24";
  ctx.strokeStyle = color;
  ctx.lineWidth = 0.028;
  polygonPath(ctx, [
    [0, -0.34],
    [0.17, -0.06],
    [0.11, 0.24],
    [0, 0.14],
    [-0.11, 0.24],
    [-0.17, -0.06],
  ]);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = "#240f2c";
  ctx.beginPath();
  ctx.arc(0, -0.15, 0.1, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#e6d6ff";
  ctx.fillRect(-0.05, -0.17, 0.028, 0.028);
  ctx.fillRect(0.022, -0.17, 0.028, 0.028);
  ctx.restore();
}

function drawHpBar(ctx: CanvasRenderingContext2D, x: number, y: number, ratio: number, color: string): void {
  const width = 0.46;
  const height = 0.055;
  const left = x - width / 2;
  const top = y - 0.46;
  ctx.save();
  ctx.fillStyle = "rgba(6,7,10,0.85)";
  roundedRectPath(ctx, left - 0.015, top - 0.015, width + 0.03, height + 0.03, 0.03);
  ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,0.22)";
  ctx.lineWidth = 0.008;
  ctx.stroke();
  const fillColor = ratio > 0.5 ? color : ratio > 0.25 ? "#e0a84f" : "#b6403c";
  ctx.fillStyle = fillColor;
  const clamped = Math.max(0, Math.min(1, ratio));
  roundedRectPath(ctx, left, top, Math.max(0.02, width * clamped), height, 0.024);
  ctx.fill();
  ctx.restore();
}

function drawUnit(
  ctx: CanvasRenderingContext2D,
  unit: ReplayUnit,
  pos: Vec,
  color: string,
  time: number,
  reduced: boolean,
  defending: boolean,
): void {
  const bob = reduced ? 0 : Math.sin(time * 3.2 + unit.id * 0.7) * 0.012;
  const x = pos.x;
  const y = pos.y;

  ctx.save();
  ctx.fillStyle = "rgba(0,0,0,0.45)";
  ctx.beginPath();
  ctx.ellipse(x, y + 0.3, 0.24, 0.085, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  if (unit.immune) {
    ctx.save();
    ctx.globalAlpha = reduced ? 0.8 : 0.55 + 0.3 * Math.sin(time * 12);
    if (unit.kind === "HUNTER") drawHunter(ctx, x, y, color, bob);
    else if (unit.kind === "BULWARK") drawBulwark(ctx, x, y, color, bob);
    else drawStrider(ctx, x, y, color, bob);
    ctx.restore();
    ctx.save();
    ctx.strokeStyle = "rgba(255,255,255,0.5)";
    ctx.lineWidth = 0.018;
    ctx.setLineDash([0.09, 0.08]);
    ctx.lineDashOffset = reduced ? 0 : time * 0.6;
    ctx.beginPath();
    ctx.arc(x, y, 0.33, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  } else if (unit.kind === "HUNTER") {
    drawHunter(ctx, x, y, color, bob);
  } else if (unit.kind === "BULWARK") {
    drawBulwark(ctx, x, y, color, bob);
  } else {
    drawStrider(ctx, x, y, color, bob);
  }

  if (defending) {
    ctx.save();
    ctx.strokeStyle = "rgba(176,214,255,0.9)";
    ctx.lineWidth = 0.035;
    ctx.beginPath();
    ctx.arc(x, y + bob, 0.36, -Math.PI * 0.75, Math.PI * 0.75);
    ctx.stroke();
    ctx.strokeStyle = "rgba(176,214,255,0.28)";
    ctx.lineWidth = 0.12;
    ctx.stroke();
    ctx.restore();
  }

  if (unit.team_id !== null) {
    drawHpBar(ctx, x, y + bob, unit.hp / (MAX_HP[unit.kind] ?? 6), color);
  }
}

export function drawDynamic(
  ctx: CanvasRenderingContext2D,
  replay: Replay,
  tick: number,
  options: DynamicOptions,
): void {
  const { index0, index1, frac } = tickPosition(tick, replay.frames.length);
  const current = replay.frames[index0];
  const next = replay.frames[index1] ?? current;
  if (!current) return;
  const blend = smoothstep(frac);
  const { time, reducedMotion, torches } = options;

  if (current.zone_radius !== null) drawZone(ctx, current.zone_radius, time, reducedMotion);
  drawWarnings(ctx, current, time, reducedMotion);
  drawPulses(ctx, current, time, reducedMotion);
  drawSeals(ctx, current, time, reducedMotion);
  drawDrops(ctx, current, time, reducedMotion);

  const corrupt = new Set(current.corrupt);
  for (const relay of current.relays) drawRelay(ctx, relay, corrupt.has(relay.id), time, reducedMotion);
  drawWells(ctx, current, time, reducedMotion);
  for (const torch of torches) drawTorchGlow(ctx, torch, time, reducedMotion);

  const positions = new Map<number, Vec>();
  for (const unit of current.units) {
    const upcoming = next.units.find((entry) => entry.id === unit.id);
    positions.set(unit.id, upcoming
      ? { x: lerpValue(unit.position.x, upcoming.position.x, blend), y: lerpValue(unit.position.y, upcoming.position.y, blend) }
      : unit.position);
  }

  for (const unit of current.units) {
    const pos = positions.get(unit.id)!;
    drawUnitRing(ctx, pos.x, pos.y, teamColor(unit.team_id), unit.kind);
  }

  const defenders = new Set(current.defends);
  const ordered = [...current.units].sort((a, b) => (positions.get(a.id)!.y - positions.get(b.id)!.y));
  for (const unit of ordered) {
    drawUnit(ctx, unit, positions.get(unit.id)!, teamColor(unit.team_id), time, reducedMotion, defenders.has(unit.id));
  }
}
