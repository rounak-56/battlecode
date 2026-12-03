export interface Vec {
  x: number;
  y: number;
}

export type UnitKind = "STRIDER" | "BULWARK" | "HUNTER";

export interface ReplayUnit {
  id: number;
  team_id: number | null;
  kind: UnitKind;
  position: Vec;
  hp: number;
  alive: boolean;
  immune: boolean;
}

export interface ReplayTeam {
  id: number;
  name: string;
  flux: number;
  objective_points: number;
}

export interface ReplayRelay {
  id: number;
  position: Vec;
  owner_team_id: number | null;
}

export interface ReplayWell {
  id: number;
  position: Vec;
  charged: boolean;
}

export type WarningKind = "PULSE" | "SEAL" | "CORRUPT" | "HUNT";

export interface ReplayWarning {
  kind: WarningKind;
  starts: number;
  tiles: [number, number][];
  relay_id: number | null;
}

export interface ReplayFrame {
  tick: number;
  units: ReplayUnit[];
  teams: ReplayTeam[];
  relays: ReplayRelay[];
  wells: ReplayWell[];
  pulses: { center: Vec }[];
  seals: { positions: Vec[] }[];
  attacks: [number, number, number, number, number][];
  defends: number[];
  harvests: number[];
  zone_radius: number | null;
  warnings: ReplayWarning[];
  corrupt: number[];
  drops: [number, number, number][];
}

export interface ReplayMap {
  width: number;
  height: number;
  walls: Vec[];
  wells: { id: number; position: Vec }[];
  relays: { id: number; position: Vec }[];
}

export interface Replay {
  schema_version: number;
  match_id: string;
  map: ReplayMap;
  frames: ReplayFrame[];
  final_state_hash: string;
}
