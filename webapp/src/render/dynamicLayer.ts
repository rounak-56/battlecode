import { SEAT_COLORS, withAlpha } from "../data/theme";
import { smoothstep, tickPosition } from "../lib/playback";
import type { Replay, ReplayFrame, ReplayRelay, ReplayUnit, Vec } from "../types/replay";
import {
  ART,
  paintSprite,
  pixelLine,
  pixelRect,
  pixelRing,
  shade,
  snapArt,
  type SpritePalette,
} from "./pixel";
import { lerp as lerpValue } from "./util";

const GRID = 20;
const CENTER = GRID / 2;
const PX = 1 / ART;
const MAX_HP: Record<string, number> = { STRIDER: 6, BULWARK: 10, HUNTER: 4 };

export interface DynamicOptions {
  time: number;
  reducedMotion: boolean;
  torches: Vec[];
}

function teamColor(team: number | null | undefined): string {
  if (team === null || team === undefined) return "#9b6fe0";
  return SEAT_COLORS[team % SEAT_COLORS.length];
}

const SHADOW = ["..oooo..", ".oooooo.", "oooooooo", ".oooooo..", "..oooo.."];
const RING = ["...aaaa...", "..a....a..", ".a......a.", "..a....a..", "...aaaa..."];

const STRIDER = [
  "....oooo....",
  "...oaaaao...",
  "..oaaaaaao..",
  "..oaassao...",
  "..oaswwao...",
  "..oasssao...",
  "...occcao...",
  "..occaacco..",
  ".ocaaaaacoo.",
  ".ocaaaaacoo.",
  "..occccco...",
  "...occcco...",
  "...obbbbo...",
  "..obo..obo..",
  "..ooo..ooo..",
];

const BULWARK = [
  ".....oooo.....",
  "....ommmmo....",
  "...omMMMMmo...",
  "...ombbbbmo...",
  "...omMMMMmo...",
  "....ommmmo....",
  "...oammmmao...",
  "..ommaaaammo..",
  ".ommaaaaaammo.",
  "ommaaaaaaaammo",
  "ommaaaaaaaammo",
  ".ommaaaaaammo.",
  "..ommaaaammo..",
  "...ommmmoo....",
  "...obbbbo.....",
  "..obbo.obbo...",
  "..oooo.oooo...",
];

const SHIELD = [
  ".oooooo.",
  "oMMMMMMo",
  "oMMaaMMo",
  "oMaaaaMo",
  "oMaaaaMo",
  "oMMaaMMo",
  "oMMMMMMo",
  ".oMMMMo.",
  "..oooo..",
];

const HUNTER = [
  "....oooo....",
  "...oggggo...",
  "..oggggggo..",
  ".oggggggggo.",
  ".oooooooooo.",
  "...osssso...",
  "...owwswo...",
  "...osssso...",
  "...occcco...",
  "..ocgggco...",
  ".occaaaacco.",
  ".ocaaaaacoo.",
  "..occcccoo..",
  "...occcco...",
  "...oggggo...",
  "....oooo....",
];

const FLAME_A = ["..o..", ".oyo.", "oywyo", ".oyo.", "..o.."];
const FLAME_B = [".o...", "oyoo.", "oywyo", ".oyyo", "..o.."];
const FLAME_PAL = { o: "#a34a17", y: "#e8a13c", w: "#ffe6a3" };
const COIN = [".oo.", "oggo", "oggo", ".oo."];
const COIN_PAL = { o: "#5a3d10", g: "#f2c14e" };
const SKULL_ICON = [".ooo.", "owwwo", "owxwo", "owwwo", ".o.o."];

function spritePalette(accent: string): SpritePalette {
  return {
    o: "#0a0705",
    a: accent,
    A: shade(accent, -0.4),
    c: "#2a2430",
    C: "#3b3342",
    s: "#d9a066",
    S: "#a87446",
    w: "#ffe9c4",
    m: "#767d86",
    M: "#b6bec8",
    b: "#191219",
    g: "#c79bff",
  };
}

function glow(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  radius: number,
  inner: string,
  outer: string,
): void {
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  const gradient = ctx.createRadialGradient(x, y, PX, x, y, radius);
  gradient.addColorStop(0, inner);
  gradient.addColorStop(0.55, outer);
  gradient.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = gradient;
  ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  ctx.restore();
}

function drawZone(ctx: CanvasRenderingContext2D, radius: number, time: number, reduced: boolean): void {
  const r = Math.max(0.4, radius);
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, GRID, GRID);
  ctx.arc(CENTER, CENTER, r, 0, Math.PI * 2, true);
  ctx.fillStyle = "rgba(96,16,18,0.16)";
  ctx.fill("evenodd");
  ctx.restore();

  const pulse = reduced ? 0.7 : 0.55 + 0.2 * Math.sin(time * 3.2);
  pixelRing(ctx, `rgba(255,110,96,${pulse * 0.5})`, CENTER, CENTER, r, {
    gap: 3,
    offset: reduced ? 0 : Math.floor(time * 6),
  });
  pixelRing(ctx, `rgba(224,74,66,${pulse * 0.28})`, CENTER, CENTER, r + PX * 2, {
    gap: 5,
    offset: reduced ? 0 : -Math.floor(time * 4),
  });
}

function drawWarnings(
  ctx: CanvasRenderingContext2D,
  frame: ReplayFrame,
  time: number,
  reduced: boolean,
): void {
  for (const warning of frame.warnings) {
    if (warning.tiles.length === 0) continue;
    const color =
      warning.kind === "PULSE" ? "#e05a56" : warning.kind === "CORRUPT" ? "#d7b26a" : "#9b6fe0";
    const pulse = reduced ? 0.7 : 0.5 + 0.3 * Math.sin(time * 5.2 + warning.starts * 0.7);
    for (const [x, y] of warning.tiles) {
      pixelRect(ctx, withAlpha(color, 0.1 + pulse * 0.08), x + PX, y + PX, 1 - 2 * PX, 1 - 2 * PX);
      const corner = 3 * PX;
      const left = x + 2 * PX;
      const top = y + 2 * PX;
      const right = x + 1 - 2 * PX;
      const bottom = y + 1 - 2 * PX;
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), left, top, corner, PX);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), left, top, PX, corner);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), right - corner, top, corner, PX);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), right - PX, top, PX, corner);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), left, bottom - PX, corner, PX);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), left, bottom - corner, PX, corner);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), right - corner, bottom - PX, corner, PX);
      pixelRect(ctx, withAlpha(color, 0.55 + pulse * 0.3), right - PX, bottom - corner, PX, corner);
      if (warning.kind === "PULSE") {
        paintSprite(ctx, SKULL_ICON, { o: "#3a0f0d", w: withAlpha(color, 0.9), x: color }, x + 0.5, y + 0.72);
      }
    }
  }
}

function drawPulses(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const pulse of frame.pulses) {
    const cx = pulse.center.x + 0.5;
    const cy = pulse.center.y + 0.5;
    const wobble = reduced ? 0 : Math.sin(time * 7) * PX;
    pixelRect(ctx, "rgba(120,20,20,0.28)", cx - 1.5, cy - 1.5, 3, 3);
    pixelRing(ctx, "rgba(255,140,128,0.75)", cx, cy, 0.52 + wobble, { gap: 2 });
    pixelRing(ctx, "rgba(224,74,66,0.5)", cx, cy, 0.36 + wobble, { gap: 4, offset: 2 });
    paintSprite(ctx, SKULL_ICON, { o: "#3a0f0d", w: "#ffd9c9", x: "#e05a56" }, cx, cy + 0.16);
  }
}

function drawSeals(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const group of frame.seals) {
    for (const pos of group.positions) {
      const x = pos.x + 0.5;
      const y = pos.y + 0.5;
      const pulse = reduced ? 0.7 : 0.5 + 0.35 * Math.sin(time * 6 + pos.x + pos.y);
      pixelRect(ctx, `rgba(130,86,200,${0.14 + pulse * 0.08})`, x - 0.5, y - 0.5, 1, 1);
      pixelLine(ctx, `rgba(180,140,245,${pulse})`, x - 0.22, y - 0.22, x + 0.22, y + 0.22, 2 * PX);
      pixelLine(ctx, `rgba(180,140,245,${pulse})`, x + 0.22, y - 0.22, x - 0.22, y + 0.22, 2 * PX);
      pixelRect(ctx, `rgba(220,190,255,${pulse})`, x - PX, y - PX, 2 * PX, 2 * PX);
    }
  }
}

function drawDrops(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const [dx, dy, amount] of frame.drops) {
    const x = dx + 0.5;
    const y = dy + 0.5;
    const bob = reduced ? 0 : Math.round(Math.sin(time * 4 + dx) * 2) * PX;
    glow(ctx, x, y + bob, 0.6, "rgba(240,190,80,0.24)", "rgba(200,140,40,0.08)");
    paintSprite(ctx, COIN, COIN_PAL, x, y + 0.16 + bob);
    if (amount > 1) {
      ctx.save();
      ctx.font = `700 ${0.17}px Silkscreen, monospace`;
      ctx.textAlign = "center";
      ctx.fillStyle = "#0a0705";
      ctx.fillText(`+${amount}`, x + PX, y - 0.24 + bob + PX);
      ctx.fillStyle = "#ffe7a8";
      ctx.fillText(`+${amount}`, x, y - 0.24 + bob);
      ctx.restore();
    }
  }
}

function drawRelays(
  ctx: CanvasRenderingContext2D,
  frame: ReplayFrame,
  time: number,
  reduced: boolean,
): void {
  const corrupt = new Set(frame.corrupt);
  for (const relay of frame.relays) {
    drawRelay(ctx, relay, corrupt.has(relay.id), time, reduced);
  }
}

function drawRelay(
  ctx: CanvasRenderingContext2D,
  relay: ReplayRelay,
  corrupted: boolean,
  time: number,
  reduced: boolean,
): void {
  const cx = snapArt(relay.position.x + 0.5);
  const cy = snapArt(relay.position.y + 0.5 - 0.08);
  const owner = relay.owner_team_id;
  const color = owner === null ? "#9aa3b0" : teamColor(owner);
  const pulse = reduced ? 0.7 : 0.55 + 0.25 * Math.sin(time * 3 + relay.id);
  const bob = reduced ? 0 : Math.round(Math.sin(time * 2.4 + relay.id) * 2) * PX;
  const gemY = cy + 0.08 + bob;

  if (owner !== null) {
    glow(ctx, cx, gemY - 0.19, 0.58, withAlpha(color, 0.38 * pulse), withAlpha(color, 0.09));
  }

  const gem = [
    "..ooo..",
    ".ohhho.",
    "ohhghho",
    "ohgwgho",
    ".ogggo.",
    "..ooo..",
  ];
  paintSprite(
    ctx,
    gem,
    { o: "#0a0705", g: color, h: shade(color, 0.6), w: "#fff6e0" },
    cx,
    gemY,
  );

  if (corrupted) {
    const jitter = reduced ? 0 : Math.round(Math.sin(time * 9) * PX);
    pixelRing(ctx, "rgba(180,130,245,0.75)", cx, cy + bob, 0.34, { gap: 2, offset: Math.floor(time * 4) });
    pixelRect(ctx, "rgba(180,130,245,0.25)", cx - 0.3 + jitter, cy - 0.3 + bob, 0.6, 0.6);
    pixelRect(ctx, "#d9b6ff", cx + jitter, cy - 0.36 + bob, PX, 2 * PX);
    pixelRect(ctx, "#d9b6ff", cx - 2 * PX + jitter, cy - 0.28 + bob, PX, PX);
    pixelRect(ctx, "#d9b6ff", cx + 2 * PX + jitter, cy - 0.24 + bob, PX, PX);
  }
}

function drawWells(ctx: CanvasRenderingContext2D, frame: ReplayFrame, time: number, reduced: boolean): void {
  for (const well of frame.wells) {
    const x = well.position.x + 0.5;
    const y = well.position.y + 0.5;
    if (!well.charged) {
      pixelRect(ctx, "rgba(0,0,0,0.25)", x - 3 * PX, y - PX, 6 * PX, 2 * PX);
      continue;
    }
    const pulse = reduced ? 0.7 : 0.5 + 0.5 * Math.sin(time * 3.6 + well.id);
    glow(ctx, x, y + 0.05, 0.92, `rgba(120,200,240,${0.2 + pulse * 0.12})`, "rgba(50,130,180,0.07)");
    const shimmer = Math.round(Math.sin(time * 5 + well.id) * 2) * PX;
    pixelRect(ctx, "#9fe0ff", x - 3 * PX + shimmer, y - PX, 2 * PX, PX);
    pixelRect(ctx, "#c8f0ff", x + shimmer, y + PX, 3 * PX, PX);
    pixelRect(ctx, "#6fb7d8", x - 2 * PX, y + 3 * PX, 2 * PX, PX);
    if (!reduced) {
      const rise = (time * 6 + well.id) % 1;
      pixelRect(ctx, `rgba(190,235,255,${1 - rise})`, x + 2 * PX, y - PX - rise * 0.4, PX, PX);
    }
  }
}

function drawTorchGlow(ctx: CanvasRenderingContext2D, torch: Vec, time: number, reduced: boolean): void {
  const flicker = reduced ? 0.85 : 0.72 + 0.18 * Math.sin(time * 8.5 + torch.x * 2.1) + 0.08 * Math.sin(time * 23);
  glow(
    ctx,
    torch.x,
    torch.y,
    1.7,
    `rgba(255,176,74,${0.26 * flicker})`,
    `rgba(210,120,40,${0.1 * flicker})`,
  );
  const frame = reduced || Math.floor(time * 9 + torch.x * 3) % 2 === 0 ? FLAME_A : FLAME_B;
  paintSprite(ctx, frame, FLAME_PAL, torch.x, torch.y + 0.1);
}

function drawHpBar(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  ratio: number,
  color: string,
): void {
  const width = 10 * PX;
  const height = 4 * PX;
  const left = snapArt(x - width / 2);
  const top = snapArt(y - 0.98);
  pixelRect(ctx, "#0a0705", left - PX, top - PX, width + 2 * PX, height + 2 * PX);
  pixelRect(ctx, "#221a13", left, top, width, height);
  const clamped = Math.max(0, Math.min(1, ratio));
  const fill = ratio > 0.5 ? color : ratio > 0.25 ? "#e0a84f" : "#c23b34";
  if (clamped > 0) {
    pixelRect(ctx, fill, left, top, Math.max(PX, width * clamped), height);
    pixelRect(ctx, "rgba(255,255,255,0.45)", left, top, Math.max(PX, width * clamped), PX);
  }
}

function drawUnit(
  ctx: CanvasRenderingContext2D,
  unit: ReplayUnit,
  pos: Vec,
  color: string,
  time: number,
  reduced: boolean,
  defending: boolean,
  options: { flash: boolean; moving: boolean; flip: boolean; lungeX: number },
): void {
  if (unit.alive === false) return;
  const footY = snapArt(pos.y + 0.34);
  const step = options.moving && !reduced ? Math.floor(time * 8 + unit.id) % 2 : 0;
  const bob = reduced
    ? 0
    : options.moving
      ? (step ? -1 : 0) * PX
      : Math.round(Math.sin(time * 2.2 + unit.id * 0.8)) * PX * 0.5;
  const cx = snapArt(pos.x + options.lungeX);

  paintSprite(ctx, SHADOW, { o: "rgba(0,0,0,0.36)" }, pos.x, footY + PX);
  paintSprite(ctx, RING, { a: withAlpha(color, 0.5) }, pos.x, footY + 2 * PX, { alpha: 0.85 });

  if (options.moving && !reduced) {
    const drift = (time * 14 + unit.id) % 1;
    pixelRect(ctx, `rgba(190,170,130,${0.22 * (1 - drift)})`, pos.x - 3 * PX - drift * 3 * PX, footY - PX, PX, PX);
    pixelRect(ctx, `rgba(190,170,130,${0.16 * (1 - drift)})`, pos.x + 2 * PX + drift * 3 * PX, footY - PX, PX, PX);
  }

  const palette = spritePalette(color);
  const rows = unit.kind === "HUNTER" ? HUNTER : unit.kind === "BULWARK" ? BULWARK : STRIDER;
  const prevAlpha = ctx.globalAlpha;
  if (unit.immune) {
    ctx.globalAlpha = reduced ? 0.85 : 0.55 + 0.3 * Math.sin(time * 12);
  }
  paintSprite(ctx, rows, palette, cx, footY + bob, {
    flip: options.flip,
    flash: options.flash,
  });
  ctx.globalAlpha = prevAlpha;

  if (unit.kind === "BULWARK") {
    const side = options.flip ? -1 : 1;
    paintSprite(
      ctx,
      SHIELD,
      { o: "#0a0705", m: "#5f666e", M: "#98a0a8", a: color },
      cx + side * 8 * PX,
      footY + PX * 2,
      { flash: options.flash },
    );
  }

  if (unit.immune) {
    pixelRing(ctx, "rgba(255,248,230,0.7)", pos.x, footY - 0.4, 0.36, {
      gap: 2,
      offset: reduced ? 0 : Math.floor(time * 8),
    });
  }

  if (defending) {
    pixelRing(ctx, "rgba(176,214,255,0.85)", pos.x, pos.y, 0.38, { gap: 2, offset: 1 });
    pixelRect(ctx, "rgba(120,180,240,0.25)", pos.x - 0.38, pos.y - 0.38, 0.76, 0.76);
  }

  if (unit.team_id !== null) {
    drawHpBar(ctx, pos.x, pos.y, unit.hp / (MAX_HP[unit.kind] ?? 6), color);
  }
}

function nearestHostileX(unit: ReplayUnit, frame: ReplayFrame): number | null {
  let best: number | null = null;
  let bestDist = Infinity;
  for (const other of frame.units) {
    if (other.id === unit.id || other.alive === false) continue;
    if (other.team_id === unit.team_id) continue;
    const dist = Math.hypot(other.position.x - unit.position.x, other.position.y - unit.position.y);
    if (dist < bestDist) {
      bestDist = dist;
      best = other.position.x + 0.5;
    }
  }
  return best;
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
  const { time, reducedMotion: reduced, torches } = options;

  if (current.zone_radius !== null) drawZone(ctx, current.zone_radius, time, reduced);
  drawWarnings(ctx, current, time, reduced);
  drawPulses(ctx, current, time, reduced);
  drawSeals(ctx, current, time, reduced);
  drawDrops(ctx, current, time, reduced);

  drawRelays(ctx, current, time, reduced);
  drawWells(ctx, current, time, reduced);
  for (const torch of torches) drawTorchGlow(ctx, torch, time, reduced);

  const previous = replay.frames[Math.max(0, index0 - 1)] ?? current;
  const prevPositions = new Map(
    previous.units.map((unit) => [unit.id, { x: unit.position.x + 0.5, y: unit.position.y + 0.5 }]),
  );
  const prevHp = new Map(previous.units.map((unit) => [unit.id, unit.hp]));
  const attacks = new Map<string, [number, number]>();
  for (const [ax, ay, gx, gy, team] of current.attacks) {
    attacks.set(`${team}:${ax},${ay}`, [gx, gy]);
  }

  const positions = new Map<number, Vec>();
  const moving = new Map<number, boolean>();
  for (const unit of current.units) {
    const upcoming = next.units.find((entry) => entry.id === unit.id);
    const pos = upcoming
      ? {
          x: lerpValue(unit.position.x, upcoming.position.x, blend) + 0.5,
          y: lerpValue(unit.position.y, upcoming.position.y, blend) + 0.5,
        }
      : { x: unit.position.x + 0.5, y: unit.position.y + 0.5 };
    positions.set(unit.id, pos);
    const before = prevPositions.get(unit.id);
    moving.set(
      unit.id,
      before ? Math.abs(pos.x - before.x) + Math.abs(pos.y - before.y) > 0.002 : false,
    );
  }

  const defenders = new Set(current.defends);
  const ordered = [...current.units]
    .filter((unit) => unit.alive !== false)
    .sort((a, b) => positions.get(a.id)!.y - positions.get(b.id)!.y);

  for (const unit of ordered) {
    const pos = positions.get(unit.id)!;
    const before = prevPositions.get(unit.id);
    const damage = before && prevHp.has(unit.id) ? (prevHp.get(unit.id) ?? unit.hp) - unit.hp : 0;
    const attack = unit.team_id !== null ? attacks.get(`${unit.team_id}:${unit.position.x},${unit.position.y}`) : undefined;

    let dir = 0;
    if (attack) dir = attack[0] + 0.5 - pos.x >= 0 ? 1 : -1;
    else if (before && Math.abs(pos.x - before.x) > 0.002) dir = pos.x - before.x >= 0 ? 1 : -1;
    else {
      const hostileX = nearestHostileX(unit, current);
      dir = hostileX !== null ? (hostileX >= pos.x ? 1 : -1) : 1;
    }

    const lunge =
      attack && !reduced ? Math.max(0, 1 - frac * 2) * 0.1 * (dir >= 0 ? 1 : -1) : 0;

    drawUnit(ctx, unit, pos, teamColor(unit.team_id), time, reduced, defenders.has(unit.id), {
      flash: damage > 0 && frac < 0.5,
      moving: moving.get(unit.id) ?? false,
      flip: dir < 0,
      lungeX: lunge,
    });
  }
}
