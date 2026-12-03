import { useMemo } from "react";
import { SEAT_COLORS, withAlpha } from "../data/theme";
import { clamp } from "../lib/playback";
import type { SimMeta } from "../types/api";
import type { Replay } from "../types/replay";

interface HudProps {
  meta: SimMeta;
  replay: Replay;
  tick: number;
  completed: boolean;
}

const START_HP: Record<string, number> = { STRIDER: 6, BULWARK: 10, HUNTER: 4 };

export function Hud({ meta, replay, tick, completed }: HudProps) {
  const frame = replay.frames[clamp(Math.round(tick), 1, replay.frames.length) - 1];

  const baseline = useMemo(() => {
    const totals = new Map<number, number>();
    for (const unit of replay.frames[0]?.units ?? []) {
      if (unit.team_id === null) continue;
      totals.set(unit.team_id, (totals.get(unit.team_id) ?? 0) + (START_HP[unit.kind] ?? 6));
    }
    return totals;
  }, [replay]);

  return (
    <section className="panel p-3">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-xs uppercase tracking-[0.16em] text-parchment">Banners</h2>
        <span className="font-mono text-[10px] text-parchment-dim">T{tick}</span>
      </div>
      <div className="mt-2 grid grid-cols-2 gap-2">
        {meta.seats.map((seatInfo) => {
          const color = SEAT_COLORS[seatInfo.seat % SEAT_COLORS.length];
          const units = frame?.units.filter((unit) => unit.team_id === seatInfo.seat) ?? [];
          const team = frame?.teams.find((entry) => entry.id === seatInfo.seat);
          const owned = frame?.relays.filter((relay) => relay.owner_team_id === seatInfo.seat).length ?? 0;
          const hp = units.reduce((sum, unit) => sum + Math.max(0, unit.hp), 0);
          const maxHp = baseline.get(seatInfo.seat) || 16;
          const fallen = units.length === 0;
          return (
            <div
              key={seatInfo.seat}
              className="min-w-0 rounded-lg border bg-black/25 p-2"
              style={{ borderColor: withAlpha(color, 0.4) }}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="flex min-w-0 items-center gap-1.5">
                  <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: color }} />
                  <span className="truncate font-display text-[11px] text-parchment-bright">{seatInfo.label}</span>
                </span>
                <span
                  className="shrink-0 rounded px-1 py-0.5 font-display text-[9px]"
                  style={{ color, backgroundColor: withAlpha(color, 0.14) }}
                >
                  {fallen ? "DEAD" : completed ? `#${seatInfo.place}` : `${units.length}U`}
                </span>
              </div>
              <p className="mt-0.5 min-w-0 truncate font-mono text-[8px] uppercase tracking-wider text-parchment-dim/70">
                Seat {seatInfo.seat + 1} · {seatInfo.agentId}
              </p>
              <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-black/60">
                <div
                  className="h-full rounded-full transition-[width] duration-200"
                  style={{ width: `${Math.min(100, (hp / maxHp) * 100)}%`, backgroundColor: fallen ? "#4a4f58" : color }}
                />
              </div>
              <div className="mt-1 grid grid-cols-4 gap-0.5 text-center font-mono text-[9px]">
                <span className="text-parchment">{hp}</span>
                <span className="text-[#8fc8ea]">{team?.flux ?? 0}</span>
                <span className="text-ember">{owned}R</span>
                <span className="text-parchment-dim">{team?.objective_points ?? 0}p</span>
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-2 grid grid-cols-4 gap-0.5 text-center font-mono text-[8px] uppercase tracking-wider text-parchment-dim/60">
        <span>hp</span>
        <span>flux</span>
        <span>relays</span>
        <span>points</span>
      </div>
    </section>
  );
}
