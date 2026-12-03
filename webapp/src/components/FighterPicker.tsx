import { useEffect, useMemo, useState } from "react";
import { FIGHTERS, type FighterFamily, type FighterInfo } from "../data/fighters";
import { SEAT_COLORS, SEAT_NAMES, withAlpha } from "../data/theme";

type Filter = "all" | FighterFamily;

const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "agent", label: "Agents" },
  { id: "bot", label: "Bots" },
];

interface FighterPickerProps {
  seat: number;
  selected: string;
  onSelect: (agentId: string) => void;
  onClose: () => void;
}

function FighterCard({
  fighter,
  seat,
  active,
  onSelect,
}: {
  fighter: FighterInfo;
  seat: number;
  active: boolean;
  onSelect: (agentId: string) => void;
}) {
  const color = SEAT_COLORS[seat % SEAT_COLORS.length];
  return (
    <button
      type="button"
      onClick={() => onSelect(fighter.id)}
      aria-pressed={active}
      className={`rounded-lg border p-2.5 text-left transition-colors ${
        active
          ? "border-ember/70 bg-ember/10"
          : "border-white/10 bg-black/25 hover:border-white/25 hover:bg-white/5"
      }`}
    >
      <div className="flex items-center gap-2">
        <span
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded border font-display text-[11px]"
          style={{
            color,
            borderColor: withAlpha(color, 0.55),
            backgroundColor: withAlpha(color, 0.12),
          }}
        >
          {fighter.sigil}
        </span>
        <div className="min-w-0">
          <p className="truncate font-display text-[11px] text-parchment-bright">{fighter.label}</p>
          <p className="truncate text-[10px] uppercase tracking-wider text-parchment-dim">
            {fighter.family === "bot" ? "Kit bot" : "Team agent"}
          </p>
        </div>
      </div>
      <p className="mt-2 line-clamp-2 text-[11px] leading-snug text-parchment-dim">{fighter.tagline}</p>
      <p className="mt-1 font-mono text-[9px] text-parchment-dim/60">{fighter.id}</p>
    </button>
  );
}

export function FighterPicker({ seat, selected, onSelect, onClose }: FighterPickerProps) {
  const [filter, setFilter] = useState<Filter>("all");
  const color = SEAT_COLORS[seat % SEAT_COLORS.length];

  useEffect(() => {
    const handle = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handle);
    return () => window.removeEventListener("keydown", handle);
  }, [onClose]);

  const shown = useMemo(
    () => (filter === "all" ? FIGHTERS : FIGHTERS.filter((fighter) => fighter.family === filter)),
    [filter],
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Pick a fighter for the ${SEAT_NAMES[seat]} seat`}
        className="panel animate-curtain-in flex max-h-[86vh] w-full max-w-3xl flex-col p-5"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="label" style={{ color }}>
              {SEAT_NAMES[seat]} seat
            </p>
            <h2 className="font-display text-xl text-parchment-bright">Choose your fighter</h2>
            <p className="mt-1 text-xs text-parchment-dim">
              Duplicates are allowed — put the same agent in every seat and watch it fight itself.
            </p>
          </div>
          <button type="button" className="btn px-2 py-1 text-[10px]" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="mt-4 flex gap-1">
          {FILTERS.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setFilter(item.id)}
              className={`btn px-2.5 py-1 text-[10px] ${filter === item.id ? "border-ember/50 text-parchment-bright" : ""}`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="mt-3 grid flex-1 grid-cols-2 gap-2 overflow-y-auto pr-1 sm:grid-cols-3 lg:grid-cols-4">
          {shown.map((fighter) => (
            <FighterCard
              key={fighter.id}
              fighter={fighter}
              seat={seat}
              active={fighter.id === selected}
              onSelect={onSelect}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
