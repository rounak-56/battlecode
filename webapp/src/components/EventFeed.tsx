import { useEffect, useMemo, useRef } from "react";
import { EVENT_COLORS } from "../data/theme";
import type { MatchEvent, SimMeta } from "../types/api";

const ICONS: Record<string, string> = {
  WARDEN: "✶",
  HUNTER_SPAWN: "◈",
  REVIVE: "✚",
  CAPTURE: "◆",
  CAPTURE_CLASH: "⚔",
  DEATH: "†",
  ELIMINATED: "✖",
};

interface EventFeedProps {
  eventsByTick: Record<string, MatchEvent[]>;
  meta: SimMeta;
  tick: number;
  follow: boolean;
  onSeek: (tick: number) => void;
}

function describe(event: MatchEvent, meta: SimMeta): string {
  const seat = event.team != null ? meta.seats.find((entry) => entry.seat === event.team)?.label : null;
  switch (event.type) {
    case "WARDEN":
      return `${event.kind ?? "Hazard"} telegraph — ${event.tiles?.length ?? 0} tiles marked`;
    case "HUNTER_SPAWN":
      return "A Warden hunter steps through a rift";
    case "REVIVE":
      return `${seat ?? "A banner"} raises a fallen unit`;
    case "CAPTURE":
      return `${seat ?? "A banner"} claims relay ${Number(event.relay ?? 0) + 1}`;
    case "CAPTURE_CLASH":
      return `Relay ${Number(event.relay ?? 0) + 1} contested`;
    case "DEATH":
      return `${seat ?? "A banner"} loses a unit (${event.cause ?? "UNKNOWN"})`;
    case "ELIMINATED":
      return `${seat ?? "A banner"} is eliminated`;
    default:
      return event.type;
  }
}

export function EventFeed({ eventsByTick, meta, tick, follow, onSeek }: EventFeedProps) {
  const listRef = useRef<HTMLDivElement | null>(null);

  const rows = useMemo(
    () =>
      Object.keys(eventsByTick)
        .map(Number)
        .sort((a, b) => a - b)
        .flatMap((eventTick) =>
          eventsByTick[String(eventTick)].map((event, index) => ({
            key: `${eventTick}-${index}`,
            tick: eventTick,
            event,
          })),
        ),
    [eventsByTick],
  );

  useEffect(() => {
    if (!follow) return;
    const list = listRef.current;
    const nodes = list?.querySelectorAll<HTMLElement>("[data-tick]");
    if (!nodes) return;
    let target: HTMLElement | null = null;
    for (const node of nodes) {
      if (Number(node.dataset.tick) > tick) break;
      target = node;
    }
    if (!list || !target) return;

    const listBounds = list.getBoundingClientRect();
    const targetBounds = target.getBoundingClientRect();
    if (targetBounds.top < listBounds.top) {
      list.scrollTop -= listBounds.top - targetBounds.top;
    } else if (targetBounds.bottom > listBounds.bottom) {
      list.scrollTop += targetBounds.bottom - listBounds.bottom;
    }
  }, [tick, follow]);

  return (
    <section className="panel flex min-h-0 flex-col p-3 lg:flex-1">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-xs uppercase tracking-[0.16em] text-parchment">Chronicle</h2>
        <span className="label">{rows.length} entries</span>
      </div>
      <div ref={listRef} className="mt-2 max-h-[240px] flex-1 overflow-y-auto pr-1 lg:max-h-none">
        {rows.length === 0 ? (
          <p className="px-1 py-6 text-center text-[11px] text-parchment-dim">The manor is quiet… for now.</p>
        ) : (
          rows.map(({ key, tick: eventTick, event }) => {
            const active = eventTick === tick;
            const color = EVENT_COLORS[event.type] ?? "#d9c9a3";
            return (
              <button
                key={key}
                type="button"
                data-tick={eventTick}
                onClick={() => onSeek(eventTick)}
                className={`flex w-full items-start gap-2 rounded px-1.5 py-1 text-left text-[11px] transition-colors ${
                  active ? "bg-white/10" : "hover:bg-white/5"
                }`}
              >
                <span className="w-8 shrink-0 pt-0.5 text-right font-mono text-[9px] text-parchment-dim">{eventTick}</span>
                <span className="w-3 shrink-0 text-center" style={{ color }}>
                  {ICONS[event.type] ?? "·"}
                </span>
                <span className={`min-w-0 ${active ? "text-parchment-bright" : "text-parchment"}`}>{describe(event, meta)}</span>
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}
