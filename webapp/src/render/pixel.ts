export const GRID = 20;
export const ART = 16; // art pixels per grid tile

export interface Metrics {
  size: number; // canvas backing size in px
  tile: number; // px per grid tile
  art: number; // px per art pixel
}

export function createMetrics(cssSize: number): Metrics {
  const art = Math.max(2, Math.min(10, Math.round(cssSize / (GRID * ART))));
  const tile = art * ART;
  return { size: tile * GRID, tile, art };
}

export function shade(hex: string, amount: number): string {
  const clean = hex.replace("#", "");
  const value = Number.parseInt(
    clean.length === 3
      ? clean
          .split("")
          .map((c) => c + c)
          .join("")
      : clean,
    16,
  );
  const channel = (shift: number) => {
    const base = (value >> shift) & 255;
    return Math.min(255, Math.max(0, Math.round(base * (1 + amount))));
  };
  return `rgb(${channel(16)}, ${channel(8)}, ${channel(0)})`;
}

const PX = 1 / ART;

export function snapArt(value: number): number {
  return Math.round(value * ART) / ART;
}

export function pixelRect(
  ctx: CanvasRenderingContext2D,
  color: string,
  x: number,
  y: number,
  w = PX,
  h = PX,
): void {
  const left = snapArt(x);
  const top = snapArt(y);
  const right = Math.max(left + PX, snapArt(x + w));
  const bottom = Math.max(top + PX, snapArt(y + h));
  ctx.fillStyle = color;
  ctx.fillRect(left, top, right - left, bottom - top);
}

export interface SpriteOptions {
  flip?: boolean;
  flash?: boolean;
  alpha?: number;
}

export type SpritePalette = Record<string, string>;

export function paintSprite(
  ctx: CanvasRenderingContext2D,
  rows: readonly string[],
  palette: SpritePalette,
  centerX: number,
  bottomY: number,
  options: SpriteOptions = {},
): void {
  let width = 0;
  for (const row of rows) width = Math.max(width, row.length);
  const left = Math.round(centerX * ART - width / 2) / ART;
  const bottom = Math.round(bottomY * ART) / ART;
  const top = bottom - rows.length * PX;
  const prevAlpha = ctx.globalAlpha;
  if (options.alpha !== undefined) ctx.globalAlpha = prevAlpha * options.alpha;

  for (let row = 0; row < rows.length; row += 1) {
    const line = rows[row];
    for (let col = 0; col < line.length; col += 1) {
      const ch = line[col];
      if (ch === "." || ch === " ") continue;
      const color = options.flash && ch !== "o" ? "#fff4dd" : palette[ch];
      if (!color) continue;
      const drawCol = options.flip ? width - 1 - col : col;
      ctx.fillStyle = color;
      ctx.fillRect(left + drawCol * PX, top + row * PX, PX, PX);
    }
  }
  ctx.globalAlpha = prevAlpha;
}

export interface RingOptions {
  size?: number;
  gap?: number;
  offset?: number;
  alpha?: number;
}

export function pixelRing(
  ctx: CanvasRenderingContext2D,
  color: string,
  cx: number,
  cy: number,
  radius: number,
  options: RingOptions = {},
): void {
  const size = options.size ?? PX;
  const count = Math.max(12, Math.round((Math.PI * 2 * radius) / PX));
  const gap = options.gap ?? 0;
  const offset = options.offset ?? 0;
  const prevAlpha = ctx.globalAlpha;
  if (options.alpha !== undefined) ctx.globalAlpha = prevAlpha * options.alpha;
  for (let i = 0; i < count; i += 1) {
    if (gap > 0 && Math.floor((i + offset) / gap) % 2 === 0) continue;
    const angle = (i / count) * Math.PI * 2;
    const x = snapArt(cx + Math.cos(angle) * radius);
    const y = snapArt(cy + Math.sin(angle) * radius);
    ctx.fillStyle = color;
    ctx.fillRect(x, y, size, size);
  }
  ctx.globalAlpha = prevAlpha;
}

export function pixelLine(
  ctx: CanvasRenderingContext2D,
  color: string,
  x1: number,
  y1: number,
  x2: number,
  y2: number,
  size = PX,
): void {
  const distance = Math.hypot(x2 - x1, y2 - y1);
  const steps = Math.max(1, Math.ceil(distance / PX));
  ctx.fillStyle = color;
  for (let i = 0; i <= steps; i += 1) {
    const t = i / steps;
    const x = snapArt(x1 + (x2 - x1) * t);
    const y = snapArt(y1 + (y2 - y1) * t);
    ctx.fillRect(x, y, size, size);
  }
}

export function pixelEllipse(
  ctx: CanvasRenderingContext2D,
  color: string,
  cx: number,
  cy: number,
  rx: number,
  ry: number,
): void {
  ctx.fillStyle = color;
  const rows = Math.max(2, Math.round((ry * 2) / PX));
  for (let row = 0; row < rows; row += 1) {
    const y = -ry + (row + 0.5) * (ry * 2 / rows);
    const half = rx * Math.sqrt(Math.max(0, 1 - (y * y) / (ry * ry)));
    if (!Number.isFinite(half)) continue;
    const left = snapArt(cx - half);
    const width = Math.max(PX, Math.round(half * 2 * ART) / ART);
    ctx.fillRect(left, snapArt(cy + y), width, PX);
  }
}
