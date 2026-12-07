import { useEffect, useRef } from "react";
import type { Playback } from "../lib/playback";
import type { MatchEvent } from "../types/api";
import type { Replay } from "../types/replay";
import { drawDynamic } from "./dynamicLayer";
import { Effects } from "./particles";
import { createMetrics } from "./pixel";
import { buildStaticLayer, type StaticInfo } from "./staticLayer";
import { spawnTickEffects } from "./tickEffects";

interface CanvasStageProps {
  replay: Replay;
  eventsByTick: Record<string, MatchEvent[]>;
  playback: Playback;
  reducedMotion: boolean;
  ariaLabel: string;
  onProgress?: (state: { tick: number; playing: boolean; completed: boolean }) => void;
  onFinished?: () => void;
}

function seedFrom(matchId: string): number {
  let hash = 2166136261;
  for (let i = 0; i < matchId.length; i += 1) {
    hash ^= matchId.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

export function CanvasStage({
  replay,
  eventsByTick,
  playback,
  reducedMotion,
  ariaLabel,
  onProgress,
  onFinished,
}: CanvasStageProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const callbacksRef = useRef({ onProgress, onFinished });

  useEffect(() => {
    callbacksRef.current = { onProgress, onFinished };
  });

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrapper = wrapRef.current;
    if (!canvas || !wrapper) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const effects = new Effects();
    effects.reduced = reducedMotion;
    effects.clear();

    let staticInfo: StaticInfo | null = null;
    let tile = 24;

    const resize = () => {
      const rect = wrapper.getBoundingClientRect();
      const nextCss = Math.max(200, Math.min(rect.width || 0, rect.height || 0));
      const metrics = createMetrics(nextCss);
      if (metrics.size === canvas.width && staticInfo) {
        canvas.style.width = `${nextCss}px`;
        canvas.style.height = `${nextCss}px`;
        return;
      }
      canvas.width = metrics.size;
      canvas.height = metrics.size;
      canvas.style.width = `${nextCss}px`;
      canvas.style.height = `${nextCss}px`;
      ctx.imageSmoothingEnabled = false;
      tile = metrics.tile;
      staticInfo = buildStaticLayer(replay.map, metrics, seedFrom(replay.match_id));
    };
    resize();

    const observer = new ResizeObserver(resize);
    observer.observe(wrapper);
    window.addEventListener("resize", resize);

    let raf = 0;
    let last = performance.now();
    let lastUi = 0;
    let lastWhole = Math.floor(playback.tick);
    let shake = 0;
    let emberTimer = 0;
    let finishedSent = false;

    const frame = (now: number) => {
      const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
      last = now;

      const previousWhole = lastWhole;
      const tickBefore = playback.tick;
      const wasPlaying = playback.playing;
      const result = playback.advance(dt);
      const tick = playback.tick;
      const whole = Math.floor(tick);

      if ((!wasPlaying && tick !== tickBefore) || tick < tickBefore || tick - tickBefore > 3) {
        effects.clear();
        lastWhole = whole;
        shake = 0;
      } else {
        for (let t = Math.max(previousWhole + 1, whole - 2); t <= whole; t += 1) {
          shake = Math.max(shake, spawnTickEffects(effects, replay, eventsByTick, t));
        }
        lastWhole = Math.max(previousWhole, whole);
      }

      shake *= Math.exp(-dt * 8);
      emberTimer += dt;
      if (!document.hidden && emberTimer > 0.22) {
        emberTimer = 0;
        if (staticInfo && staticInfo.torches.length > 0) {
          const torch = staticInfo.torches[Math.floor(Math.random() * staticInfo.torches.length)];
          effects.ember(torch.x + (Math.random() - 0.5) * 0.5, torch.y - 0.1);
        }
      }

      effects.update(dt);

      const size = canvas.width;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.imageSmoothingEnabled = false;
      ctx.fillStyle = "#0a0705";
      ctx.fillRect(0, 0, size, size);
      if (staticInfo) {
        const shakePx = reducedMotion ? 0 : Math.min(size * 0.01, shake * size * 0.006);
        const ox = shakePx > 0 ? Math.round(((Math.random() - 0.5) * shakePx * 2) / 2) * 2 : 0;
        const oy = shakePx > 0 ? Math.round(((Math.random() - 0.5) * shakePx * 2) / 2) * 2 : 0;
        ctx.drawImage(staticInfo.canvas, ox, oy);
        ctx.setTransform(tile, 0, 0, tile, ox, oy);
        drawDynamic(ctx, replay, tick, {
          time: now / 1000,
          reducedMotion,
          torches: staticInfo.torches,
        });
        effects.draw(ctx);
      }

      if (now - lastUi > 100) {
        lastUi = now;
        callbacksRef.current.onProgress?.({
          tick: playback.displayTick,
          playing: playback.playing,
          completed: playback.completed,
        });
      }

      if (result.finished && !finishedSent) {
        finishedSent = true;
        callbacksRef.current.onFinished?.();
      }
      if (playback.playing && playback.tick < playback.totalTicks) finishedSent = false;

      raf = requestAnimationFrame(frame);
    };

    raf = requestAnimationFrame(frame);

    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      window.removeEventListener("resize", resize);
      effects.clear();
    };
  }, [replay, eventsByTick, playback, reducedMotion]);

  return (
    <div ref={wrapRef} className="flex h-full w-full items-center justify-center">
      <canvas
        ref={canvasRef}
        role="img"
        aria-label={ariaLabel}
        style={{ imageRendering: "pixelated" }}
        className="shadow-[0_18px_60px_rgba(0,0,0,0.55)]"
      />
    </div>
  );
}
