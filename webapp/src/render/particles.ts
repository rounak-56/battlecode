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
      color: "#e0a84f",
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
    for (const item of this.items) {
      const t = Math.max(0, item.life / item.maxLife);
      ctx.save();
      ctx.globalAlpha = Math.min(1, t * 1.4);

      if (item.kind === "slash") {
        const mx = (item.x + item.x2) / 2;
        const my = (item.y + item.y2) / 2;
        const dx = item.x2 - item.x;
        const dy = item.y2 - item.y;
        const norm = Math.hypot(dx, dy) || 1;
        const cx = mx - (dy / norm) * item.curve;
        const cy = my + (dx / norm) * item.curve;
        ctx.lineCap = "round";
        ctx.strokeStyle = item.color;
        ctx.globalAlpha = t * 0.85;
        ctx.lineWidth = item.size;
        ctx.beginPath();
        ctx.moveTo(item.x, item.y);
        ctx.quadraticCurveTo(cx, cy, item.x2, item.y2);
        ctx.stroke();
        ctx.strokeStyle = "rgba(255,248,230,0.9)";
        ctx.lineWidth = item.size * 0.32;
        ctx.stroke();
      } else if (item.kind === "spark") {
        ctx.fillStyle = item.color;
        ctx.beginPath();
        ctx.arc(item.x, item.y, item.size, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = item.color;
        ctx.lineWidth = item.size * 0.4;
        ctx.beginPath();
        ctx.moveTo(item.x, item.y);
        ctx.lineTo(item.x - item.vx * 0.035, item.y - item.vy * 0.035);
        ctx.stroke();
      } else if (item.kind === "ring") {
        const radius = 0.08 + (1 - t) * item.size;
        ctx.strokeStyle = item.color;
        ctx.lineWidth = 0.06 * t + 0.012;
        ctx.beginPath();
        ctx.arc(item.x, item.y, radius, 0, Math.PI * 2);
        ctx.stroke();
      } else if (item.kind === "text") {
        ctx.font = `700 ${item.size}px Silkscreen, monospace`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.lineWidth = 0.06;
        ctx.strokeStyle = "rgba(8,9,12,0.9)";
        ctx.strokeText(item.text, item.x, item.y - 0.3);
        ctx.fillStyle = item.color;
        ctx.fillText(item.text, item.x, item.y - 0.3);
      } else if (item.kind === "ash") {
        ctx.fillStyle = item.color;
        ctx.fillRect(item.x, item.y, item.size, item.size);
      } else if (item.kind === "beam") {
        ctx.lineCap = "round";
        ctx.strokeStyle = item.color;
        ctx.globalAlpha = t * 0.22;
        ctx.lineWidth = 0.16;
        ctx.beginPath();
        ctx.moveTo(item.x, item.y);
        ctx.lineTo(item.x2, item.y2);
        ctx.stroke();
        ctx.globalAlpha = t * 0.9;
        ctx.lineWidth = 0.035;
        ctx.strokeStyle = "#fff6dd";
        ctx.stroke();
      } else if (item.kind === "portal") {
        ctx.strokeStyle = item.color;
        ctx.lineWidth = 0.04;
        for (let i = 0; i < 2; i += 1) {
          ctx.beginPath();
          ctx.arc(item.x, item.y, item.size * (0.7 + i * 0.35), item.rot + i, item.rot + i + Math.PI * 1.25);
          ctx.stroke();
        }
      } else if (item.kind === "rune") {
        ctx.fillStyle = item.color;
        ctx.globalAlpha = t * 0.32;
        ctx.fillRect(item.x - item.size / 2, item.y - item.size / 2, item.size, item.size);
        ctx.globalAlpha = t * 0.95;
        ctx.strokeStyle = item.color;
        ctx.lineWidth = 0.035;
        ctx.strokeRect(item.x - item.size / 2, item.y - item.size / 2, item.size, item.size);
      } else if (item.kind === "ember") {
        ctx.fillStyle = item.color;
        ctx.beginPath();
        ctx.arc(item.x, item.y, item.size, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.restore();
    }
  }
}
