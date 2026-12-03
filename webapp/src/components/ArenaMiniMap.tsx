import { useEffect, useState } from "react";
import { DUNGEON, SEAT_COLORS } from "../data/theme";
import { fetchArenaLayout, type ArenaLayout } from "../lib/arenaParse";

interface ArenaMiniMapProps {
  arenaId: string;
  className?: string;
}

export function ArenaMiniMap({ arenaId, className }: ArenaMiniMapProps) {
  const [layout, setLayout] = useState<ArenaLayout | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLayout(null);
    fetchArenaLayout(arenaId)
      .then((next) => {
        if (!cancelled) setLayout(next);
      })
      .catch(() => {
        if (!cancelled) setLayout(null);
      });
    return () => {
      cancelled = true;
    };
  }, [arenaId]);

  const width = layout?.width ?? 20;
  const height = layout?.height ?? 20;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className={className}
      role="img"
      aria-label={`Map preview for ${arenaId}`}
    >
      <rect width={width} height={height} fill="#0f1218" />
      {layout ? (
        <>
          {[...layout.walls].map((key) => {
            const [x, y] = key.split(",").map(Number);
            return <rect key={key} x={x + 0.06} y={y + 0.06} width={0.88} height={0.88} fill="#2a303b" />;
          })}
          {layout.relays.map((point, index) => (
            <rect
              key={`relay-${index}`}
              x={point.x + 0.33}
              y={point.y + 0.33}
              width={0.34}
              height={0.34}
              fill={DUNGEON.relay}
              transform={`rotate(45 ${point.x + 0.5} ${point.y + 0.5})`}
            />
          ))}
          {layout.wells.map((point, index) => (
            <circle
              key={`well-${index}`}
              cx={point.x + 0.5}
              cy={point.y + 0.5}
              r={0.2}
              fill="none"
              stroke={DUNGEON.well}
              strokeWidth={0.14}
            />
          ))}
          {layout.spawns.map((spawn, index) => (
            <circle
              key={`spawn-${index}`}
              cx={spawn.pos.x + 0.5}
              cy={spawn.pos.y + 0.5}
              r={0.18}
              fill={SEAT_COLORS[spawn.team % SEAT_COLORS.length]}
            />
          ))}
        </>
      ) : (
        <rect x={4} y={4} width={12} height={12} fill="none" stroke="#2b313c" strokeWidth={0.4} className="animate-slow-pulse" />
      )}
      <rect x={0.04} y={0.04} width={width - 0.08} height={height - 0.08} fill="none" stroke="rgba(217,201,163,0.18)" strokeWidth={0.08} />
    </svg>
  );
}
