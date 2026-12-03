import { FIGHTER_BY_ID } from "../data/fighters";
import { SEAT_COLORS, SEAT_NAMES, withAlpha } from "../data/theme";

interface SeatSlotProps {
  seat: number;
  agentId: string;
  onOpen: () => void;
}

export function SeatSlot({ seat, agentId, onOpen }: SeatSlotProps) {
  const color = SEAT_COLORS[seat % SEAT_COLORS.length];
  const fighter = FIGHTER_BY_ID[agentId];

  return (
    <button
      type="button"
      onClick={onOpen}
      className={`seat-border-${seat} group flex w-full min-w-0 items-center gap-3 rounded-lg border bg-black/25 p-2.5 text-left transition-colors hover:bg-white/5`}
      aria-label={`Seat ${seat + 1}, ${SEAT_NAMES[seat]}: ${fighter?.label ?? agentId}. Change fighter.`}
    >
      <span
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded font-display text-xs"
        style={{ color, backgroundColor: withAlpha(color, 0.12), border: `1px solid ${withAlpha(color, 0.5)}` }}
      >
        {fighter?.sigil ?? "?"}
      </span>
      <span className="min-w-0 flex-1">
        <span className="label block" style={{ color }}>
          Seat {seat + 1} · {SEAT_NAMES[seat]}
        </span>
        <span className="block truncate font-display text-[12px] text-parchment-bright">
          {fighter?.label ?? agentId}
        </span>
        <span className="block truncate text-[10px] text-parchment-dim">{fighter?.tagline ?? "Unknown fighter"}</span>
      </span>
      <span className="font-display text-[9px] uppercase tracking-widest text-parchment-dim transition-colors group-hover:text-parchment">
        Edit
      </span>
    </button>
  );
}
