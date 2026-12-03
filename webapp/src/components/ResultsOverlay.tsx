import { SEAT_COLORS, withAlpha } from "../data/theme";
import type { SimMeta } from "../types/api";

interface ResultsOverlayProps {
  meta: SimMeta;
  arenaName: string;
  onRewatch: () => void;
  onRerun: () => void;
  onExit: () => void;
}

export function ResultsOverlay({ meta, arenaName, onRewatch, onRerun, onExit }: ResultsOverlayProps) {
  const ordered = [...meta.seats].sort((a, b) => a.place - b.place || a.seat - b.seat);
  const winners = ordered.filter((seat) => seat.place === 1);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="results-title"
        className="panel animate-curtain-in flex max-h-[90vh] w-full max-w-2xl flex-col overflow-y-auto p-5 sm:p-6"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="label">Match resolved</p>
            <h2 id="results-title" className="font-display text-2xl text-parchment-bright">
              {winners.length === 1 ? `${winners[0].label} holds the manor` : "The manor stays contested"}
            </h2>
            <p className="mt-1 text-xs text-parchment-dim">
              {arenaName} · seed {meta.seed} · {meta.ticks} ticks
            </p>
          </div>
          <div className="panel-inset px-3 py-2 text-right">
            <p className="label">Match hash</p>
            <p className="font-mono text-[11px] text-parchment">{meta.matchId}</p>
          </div>
        </div>

        <div className="mt-4 flex flex-col gap-1.5">
          {ordered.map((seat) => {
            const color = SEAT_COLORS[seat.seat % SEAT_COLORS.length];
            const faults = seat.faults.length;
            return (
              <div
                key={seat.seat}
                className="flex items-center gap-3 rounded-lg border bg-black/25 px-3 py-2"
                style={{ borderColor: withAlpha(color, seat.place === 1 ? 0.65 : 0.25) }}
              >
                <span className="w-8 shrink-0 text-center font-display text-lg text-parchment-bright">
                  {seat.tied ? `T${seat.place}` : seat.place}
                  <span className="align-super text-[9px] text-parchment-dim">
                    {seat.place === 1 ? "st" : seat.place === 2 ? "nd" : seat.place === 3 ? "rd" : "th"}
                  </span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />
                    <span className="truncate font-display text-xs text-parchment-bright">{seat.label}</span>
                  </span>
                  <span className="block truncate font-mono text-[9px] uppercase tracking-wider text-parchment-dim/70">
                    {seat.agentId}
                    {faults > 0 ? ` · ${faults} fault${faults === 1 ? "" : "s"}` : ""}
                    {seat.startupError ? " · startup failed" : ""}
                  </span>
                </span>
                <span className="grid shrink-0 grid-cols-3 gap-3 text-right font-mono text-[10px]">
                  <span>
                    <span className="block text-parchment">{seat.tournamentPoints}</span>
                    <span className="block text-[8px] uppercase tracking-wider text-parchment-dim/60">pts</span>
                  </span>
                  <span>
                    <span className="block text-ember">{seat.relayPoints}</span>
                    <span className="block text-[8px] uppercase tracking-wider text-parchment-dim/60">relay</span>
                  </span>
                  <span>
                    <span className="block text-parchment">{seat.alive ? seat.hp : 0}</span>
                    <span className="block text-[8px] uppercase tracking-wider text-parchment-dim/60">
                      {seat.alive ? "hp" : `out t${seat.elimTick ?? "?"}`}
                    </span>
                  </span>
                </span>
              </div>
            );
          })}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/5 pt-3 font-mono text-[9px] uppercase tracking-wider text-parchment-dim/60">
          <span>sim {Math.round(meta.simMs)} ms</span>
          <span>
            {faultTotal(meta)} total agent faults
          </span>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" className="btn flex-1" onClick={onRewatch}>
            Rewatch
          </button>
          <button type="button" className="btn btn-primary flex-1" onClick={onRerun}>
            Run again · new seed
          </button>
          <button type="button" className="btn flex-1" onClick={onExit}>
            Change field
          </button>
        </div>
      </div>
    </div>
  );
}

function faultTotal(meta: SimMeta): number {
  return meta.seats.reduce((sum, seat) => sum + seat.faults.length, 0);
}
