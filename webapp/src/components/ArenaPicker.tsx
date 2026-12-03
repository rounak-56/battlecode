import { ARENAS, type ArenaTag } from "../data/arenas";
import { prettifyArenaName } from "../data/theme";
import { ArenaMiniMap } from "./ArenaMiniMap";

const TAG_STYLE: Record<ArenaTag, string> = {
  manor: "text-ember",
  extreme: "text-blood",
  generated: "text-arcane",
};

interface ArenaPickerProps {
  arenaId: string;
  onSelect: (id: string) => void;
}

export function ArenaPicker({ arenaId, onSelect }: ArenaPickerProps) {
  return (
    <section className="panel flex min-h-0 min-w-0 flex-col p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="label">The Manor</p>
          <h2 className="font-display text-lg text-parchment-bright">Choose an arena</h2>
        </div>
        <span className="label">{ARENAS.length} maps</span>
      </div>

      <div className="mt-3 grid max-h-[380px] grid-cols-2 gap-2 overflow-y-auto pr-1 sm:grid-cols-3">
        {ARENAS.map((arena) => {
          const selected = arena.id === arenaId;
          return (
            <button
              key={arena.id}
              type="button"
              onClick={() => onSelect(arena.id)}
              aria-pressed={selected}
              className={`group min-w-0 rounded-lg border p-1.5 text-left transition-colors ${
                selected
                  ? "border-ember/70 bg-ember/10 shadow-glow"
                  : "border-white/10 bg-black/25 hover:border-white/25 hover:bg-white/5"
              }`}
            >
              <ArenaMiniMap arenaId={arena.id} className="aspect-square w-full rounded-sm" />
              <p className="mt-1.5 truncate font-display text-[10px] tracking-wide text-parchment">
                {prettifyArenaName(arena.name)}
              </p>
              <p className="flex items-center justify-between text-[9px] uppercase tracking-wider text-parchment-dim">
                <span className={TAG_STYLE[arena.tag]}>{arena.tag}</span>
                <span>
                  {arena.relays}R · {arena.wells}W
                </span>
              </p>
            </button>
          );
        })}
      </div>
    </section>
  );
}
