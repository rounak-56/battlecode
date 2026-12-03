import { useState } from "react";
import { eventTicks, type Playback } from "../lib/playback";
import type { MatchEvent } from "../types/api";

const SPEEDS = [0.5, 1, 2, 4];

interface TransportProps {
  playback: Playback;
  eventsByTick: Record<string, MatchEvent[]>;
  tick: number;
  playing: boolean;
  onSync: () => void;
}

export function Transport({ playback, eventsByTick, tick, playing, onSync }: TransportProps) {
  const [speed, setSpeed] = useState(playback.speed);
  const marks = eventTicks(eventsByTick);
  const total = playback.totalTicks;

  const cycleSpeed = () => {
    const next = SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length];
    playback.speed = next;
    setSpeed(next);
    onSync();
  };

  return (
    <section className="panel flex flex-col gap-2 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="btn px-2.5" onClick={() => { playback.restart(); onSync(); }} aria-label="Restart match">
          ↺
        </button>
        <button type="button" className="btn px-2.5" onClick={() => { playback.step(-1); onSync(); }} aria-label="Step back one tick">
          −1
        </button>
        <button
          type="button"
          className="btn btn-primary min-w-[84px] px-3"
          onClick={() => { playback.toggle(); onSync(); }}
          aria-label={playing ? "Pause playback" : "Play match"}
        >
          {playing ? "❚❚ Pause" : "▶ Play"}
        </button>
        <button type="button" className="btn px-2.5" onClick={() => { playback.step(1); onSync(); }} aria-label="Step forward one tick">
          +1
        </button>
        <button type="button" className="btn px-2.5" onClick={cycleSpeed} aria-label={`Playback speed ${speed} times`}>
          {speed}×
        </button>
        <span className="ml-auto font-mono text-[11px] text-parchment-dim">
          T{String(tick).padStart(3, "0")} / {total}
        </span>
      </div>

      <div>
        <div className="relative mb-1 h-1.5">
          {marks.map((mark) => (
            <span
              key={mark}
              className="absolute top-0 h-1.5 w-1 -translate-x-1/2 rounded-sm bg-parchment/35"
              style={{ left: `${((mark - 1) / Math.max(1, total - 1)) * 100}%` }}
            />
          ))}
        </div>
        <input
          type="range"
          min={1}
          max={total}
          step={1}
          value={Math.min(total, Math.max(1, tick))}
          onChange={(event) => {
            playback.pause();
            playback.seek(Number(event.target.value));
            onSync();
          }}
          aria-label="Match timeline"
          className="w-full accent-[#e0a84f]"
        />
        <div className="flex justify-between font-mono text-[8px] uppercase tracking-widest text-parchment-dim/60">
          <span>tick 1</span>
          <span>event markers shown above the timeline</span>
          <span>tick {total}</span>
        </div>
      </div>
    </section>
  );
}
