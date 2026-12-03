export const SEAT_COLORS = ["#e05a56", "#4fbf8b", "#e0a84f", "#9b6fe0"] as const;
export const SEAT_NAMES = ["Crimson", "Verdant", "Amber", "Violet"] as const;

export const DUNGEON = {
  ink: "#08090c",
  floor: "#14161c",
  floorAlt: "#171a21",
  floorWarm: "#1c1a19",
  wall: "#22262f",
  wallTop: "#2d323e",
  wallEdge: "#0e1015",
  grout: "#0b0d11",
  torch: "#e8a84f",
  relay: "#d7b26a",
  well: "#6fa8d6",
  blood: "#b6403c",
  arcane: "#9b6fe0",
  parchment: "#d9c9a3",
  parchmentDim: "#a99a78",
} as const;

export const EVENT_COLORS: Record<string, string> = {
  DEATH: "#e05a56",
  CAPTURE: "#e0a84f",
  CAPTURE_CLASH: "#d9c9a3",
  WARDEN: "#9b6fe0",
  HUNTER_SPAWN: "#9b6fe0",
  REVIVE: "#4fbf8b",
  ELIMINATED: "#e05a56",
};

export function seatColor(seat: number): string {
  return SEAT_COLORS[seat % SEAT_COLORS.length];
}

export function withAlpha(hex: string, alpha: number): string {
  const clean = hex.replace("#", "");
  const value = Number.parseInt(clean.length === 3 ? clean.split("").map((c) => c + c).join("") : clean, 16);
  const r = (value >> 16) & 255;
  const g = (value >> 8) & 255;
  const b = value & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export function prettifyArenaName(name: string): string {
  if (name.includes(" ")) return name;
  return name
    .toLowerCase()
    .split(/[_\s]+/)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}
