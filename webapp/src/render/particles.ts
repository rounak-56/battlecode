import { pixelLine, pixelRect, pixelRing, snapArt } from "./pixel";

type EffectKind =
  | "slash"
  | "spark"
  | "ring"
  | "text"
  | "ash"
  | "beam"
  | "portal"
  | "rune"
  | "ember";

interface Effect {
  kind: EffectKind;
  x: number;
  y: number;
  x2: number;
  y2: number;
  color: string;
  life: number;
  maxLife: number;
  size: number;
  text: string;
  vx: number;
  vy: number;
  rot: number;
  curve: number;
}

const MAX_EFFECTS = 420;
const PX = 1 / 16;

export class Effects {
  private items: Effect[] = [];
  reduced = false;

  clear(): void {
    this.items = [];
  }

  private push(effect: Partial<Effect> & Pick<Effect, "kind" | "x" | "y" | "color">): void {
    const maxLife = effect.maxLife ?? 0.5;
    this.items.push({
      kind: effect.kind,
      x: effect.x,
      y: effect.y,
      x2: effect.x2 ?? effect.x,
      y2: effect.y2 ?? effect.y,
      color: effect.color,
      life: maxLife,
      maxLife,
      size: effect.size ?? 0.3,
      text: effect.text ?? "",
      vx: effect.vx ?? 0,
      vy: effect.vy ?? 0,
      rot: effect.rot ?? 0,
      curve: effect.curve ?? 0,
    });
    if (this.items.length > MAX_EFFECTS) this.items.splice(0, this.items.length - MAX_EFFECTS);
  }

  slash(x1: number, y1: number, x2: number, y2: number, color: string): void {
    const dx = x2 - x1;
    const dy = y2 - y1;
    const length = Math.hypot(dx, dy) || 1;
    this.push({
      kind: "slash",
      x: x1,
      y: y1,
      x2,
      y2,
      color,
      maxLife: 0.24,
      size: 0.07,
      curve: (Math.random() > 0.5 ? 1 : -1) * Math.min(0.35, length * 0.18),
    });
    this.sparks(x2, y2, color, this.reduced ? 2 : 6);
  }

  sparks(x: number, y: number, color: string, count = 7): void {
    const total = this.reduced ? Math.min(2, count) : count;
    for (let i = 0; i < total; i += 1) {
      const angle = Math.random() * Math.PI * 2;
      const speed = 0.6 + Math.random() * 1.4;
      this.push({
        kind: "spark",
        x,
        y,
        color,
        maxLife: 0.22 + Math.random() * 0.22,
        size: 0.025 + Math.random() * 0.03,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
      });
    }
  }

  ring(x: number, y: number, color: string, size = 0.9, maxLife = 0.5): void {
    this.push({ kind: "ring", x, y, color, size, maxLife });
  }

  shockwave(x: number, y: number, color: string): void {
    this.push({ kind: "ring", x, y, color, size: 2.4, maxLife: 0.55 });
    this.push({ kind: "ring", x, y, color, size: 1.4, maxLife: 0.4 });
    this.sparks(x, y, color, 12);
  }

  text(x: number, y: number, label: string, color: string, size = 0.28): void {
    this.push({ kind: "text", x, y, color, text: label, size, maxLife: 1.0 });
  }

  ash(x: number, y: number, color: string): void {
    const total = this.reduced ? 4 : 12;
    for (let i = 0; i < total; i += 1) {
      this.push({
        kind: "ash",
        x: x + (Math.random() - 0.5) * 0.3,
        y: y + (Math.random() - 0.5) * 0.3,
        color,
        maxLife: 0.7 + Math.random() * 0.6,
        size: 0.03 + Math.random() * 0.035,
        vx: (Math.random() - 0.5) * 0.35,
        vy: -0.25 - Math.random() * 0.4,
      });
    }
  }

  beam(x1: number, y1: number, x2: number, y2: number, color: string, maxLife = 0.6): void {
    this.push({ kind: "beam", x: x1, y: y1, x2, y2, color, maxLife });
  }

  portal(x: number, y: number, color: string): void {
    this.push({ kind: "portal", x, y, color, size: 0.42, maxLife: 0.8 });
    this.sparks(x, y, color, 8);
  }

  rune(x: number, y: number, color: string): void {
    this.push({ kind: "rune", x, y, color, maxLife: 0.55, size: 0.92 });
  }

  ember(x: number, y: number): void {
    if (this.reduced) return;
    this.push({
      kind: "ember",
      x,
      y,
      color: "#e8a13c",
      maxLife: 2.4 + Math.random() * 1.6,
      size: 0.018 + Math.random() * 0.014,
      vx: (Math.random() - 0.5) * 0.18,
      vy: -0.18 - Math.random() * 0.22,
    });
  }

  update(dt: number): void {
    for (const item of this.items) {
      item.life -= dt;
      item.rot += dt * 3.2;
      if (item.kind === "text") {
        item.y -= dt * 0.42;
      } else if (item.kind === "ash" || item.kind === "ember" || item.kind === "spark") {
        item.x += item.vx * dt;
        item.y += item.vy * dt;
        if (item.kind === "ash") item.vy -= dt * 0.15;
        if (item.kind === "ember") item.vx += Math.sin(item.life * 4) * dt * 0.05;
      }
    }
    this.items = this.items.filter((item) => item.life > 0);
  }

  draw(ctx: CanvasRenderingContext2D): void {
    ctx.imageSmoothingEnabled = false;
    for (const item of this.items) {
      const t = Math.max(0, item.life / item.maxLife);
      ctx.save();
      ctx.globalAlpha = Math.min(1, t * 1.4);

      if (item.kind === "slash") {
        const midX = (item.x + item.x2) / 2;
        const midY = (item.y + item.y2) / 2;
        const dx = item.x2 - item.x;
        const dy = item.y2 - item.y;
        const norm = Math.hypot(dx, dy) || 1;
        const cx = midX - (dy / norm) * item.curve;
        const cy = midY + (dx / norm) * item.curve;
        const samples = 16;
        for (let i = 0; i <= samples; i += 1) {
          const u = i / samples;
          const v = 1 - u;
          const x = v * v * item.x + 2 * v * u * cx + u * u * item.x2;
          const y = v * v * item.y + 2 * v * u * cy + u * u * item.y2;
          const lean = Math.abs(u - 0.5) * 2;
          const size = lean > 0.75 ? PX : PX * 2;
          ctx.globalAlpha = t * (0.9 - lean * 0.4);
          pixelRect(ctx, item.color, x, y, size, size);
        }
        ctx.globalAlpha = t * 0.9;
        for (let i = 2; i <= samples - 2; i += 2) {
          const u = i / samples;
          const v = 1 - u;
          const x = v * v * item.x + 2 * v * u * cx + u * u * item.x2;
          const y = v * v * item.y + 2 * v * u * cy + u * u * item.y2;
          pixelRect(ctx, "#fff6e2", x, y, PX, PX);
        }
      } else if (item.kind === "spark") {
        pixelLine(ctx, item.color, item.x, item.y, item.x - item.vx * 0.05, item.y - item.vy * 0.05, PX);
        pixelRect(ctx, item.color, item.x, item.y, PX * 2, PX * 2);
      } else if (item.kind === "ring") {
        const radius = 0.08 + (1 - t) * item.size;
        pixelRing(ctx, item.color, item.x, item.y, radius, {
          gap: 2,
          offset: Math.floor(item.rot * 2),
        });
      } else if (item.kind === "text") {
        ctx.font = `700 ${item.size}px Silkscreen, monospace`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        const x = snapArt(item.x);
        const y = snapArt(item.y - 0.3);
        ctx.fillStyle = "#0a0705";
        ctx.fillText(item.text, x + PX * 2, y + PX * 2);
        ctx.lineWidth = PX * 3;
        ctx.strokeStyle = "#0a0705";
        ctx.strokeText(item.text, x, y);
        ctx.fillStyle = item.color;
        ctx.fillText(item.text, x, y);
      } else if (item.kind === "ash") {
        pixelRect(ctx, item.color, item.x, item.y, PX * 2, PX * 2);
      } else if (item.kind === "beam") {
        ctx.globalAlpha = t * 0.2;
        pixelLine(ctx, item.color, item.x, item.y, item.x2, item.y2, PX * 4);
        ctx.globalAlpha = t * 0.9;
        pixelLine(ctx, item.color, item.x, item.y, item.x2, item.y2, PX * 2);
        pixelLine(ctx, "#fff6dd", item.x, item.y, item.x2, item.y2, PX);
      } else if (item.kind === "portal") {
        for (let i = 0; i < 2; i += 1) {
          pixelRing(ctx, item.color, item.x, item.y, item.size * (0.7 + i * 0.35), {
            gap: 2,
            offset: Math.floor(item.rot * 4) + i * 3,
          });
        }
      } else if (item.kind === "rune") {
        const half = item.size / 2;
        ctx.globalAlpha = t * 0.28;
        pixelRect(ctx, item.color, item.x - half, item.y - half, item.size, item.size);
        ctx.globalAlpha = t * 0.95;
        const x0 = item.x - half;
        const y0 = item.y - half;
        pixelRect(ctx, item.color, x0, y0, item.size, PX);
        pixelRect(ctx, item.color, x0, y0 + item.size - PX, item.size, PX);
        pixelRect(ctx, item.color, x0, y0, PX, item.size);
        pixelRect(ctx, item.color, x0 + item.size - PX, y0, PX, item.size);
        pixelRect(ctx, item.color, item.x - PX, item.y - PX, PX * 2, PX * 2);
      } else if (item.kind === "ember") {
        pixelRect(ctx, item.color, item.x, item.y, PX, PX);
      }

      ctx.restore();
    }
  }
}
