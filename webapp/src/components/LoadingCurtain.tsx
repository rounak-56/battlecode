import { useEffect, useState } from "react";
import { ArenaMiniMap } from "./ArenaMiniMap";

const FLAVOR = [
  "The Warden is listening.",
  "Flux wells hum beneath the stone.",
  "Relays remember every hand that claimed them.",
  "Four banners. One manor.",
  "The agents are deciding, as agents do.",
];

interface LoadingCurtainProps {
  arenaId: string;
  arenaName: string;
  onCancel: () => void;
}

export function LoadingCurtain({ arenaId, arenaName, onCancel }: LoadingCurtainProps) {
  const [elapsed, setElapsed] = useState(0);
  const [line, setLine] = useState(0);

  useEffect(() => {
    const tick = window.setInterval(() => setElapsed((value) => value + 1), 1000);
    const rotate = window.setInterval(() => setLine((value) => (value + 1) % FLAVOR.length), 3400);
    return () => {
      window.clearInterval(tick);
      window.clearInterval(rotate);
    };
  }, []);

  const status = elapsed >= 25 ? "Still deciding — heavy agents take a while." : "Agents are deciding…";

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-dungeon-950/90 p-4 backdrop-blur-sm">
      <div className="panel animate-curtain-in flex w-full max-w-md flex-col items-center p-8 text-center">
        <p className="label">Match in progress</p>
        <h2 className="mt-1 font-display text-2xl text-parchment-bright">Entering the manor</h2>
        <p className="mt-1 text-xs uppercase tracking-[0.2em] text-parchment-dim">{arenaName}</p>

        <div className="relative mt-6 h-48 w-48">
          <div
            className="absolute inset-0 rounded-full border border-dashed border-arcane/40"
            style={{ animation: "runeSpin 16s linear infinite" }}
          />
          <div
            className="absolute inset-4 rounded-full border border-dotted border-ember/30"
            style={{ animation: "runeSpin 11s linear infinite reverse" }}
          />
          <ArenaMiniMap arenaId={arenaId} className="absolute inset-8 rounded-full border border-white/10" />
        </div>

        <p className="mt-6 min-h-[2.5rem] text-sm text-parchment" aria-live="polite">
          {FLAVOR[line]}
        </p>
        <p className="mt-1 font-mono text-[11px] text-parchment-dim">{status}</p>
        <p className="mt-1 font-mono text-[10px] text-parchment-dim/70">{elapsed}s</p>

        <button type="button" className="btn mt-5" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}
