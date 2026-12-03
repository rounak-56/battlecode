import type { Replay, UnitKind, Vec } from "./replay";

export interface SimSeatRequest {
  agentId: string;
}

export interface SimRequest {
  seed: number;
  arenaId: string;
  seats: SimSeatRequest[];
}

export interface SeatFault {
  tick: number;
  code: string;
}

export interface SeatResult {
  seat: number;
  agentId: string;
  label: string;
  relayPoints: number;
  hp: number;
  alive: boolean;
  elimTick: number | null;
  faults: SeatFault[];
  startupError: string | null;
  avgMs: number | null;
  maxMs: number | null;
  place: number;
  tied: boolean;
  tournamentPoints: number;
}

export interface SimMeta {
  matchId: string;
  arenaId: string;
  arenaName: string;
  seed: number;
  simMs: number;
  ticks: number;
  seats: SeatResult[];
}

export interface MatchEvent {
  tick: number;
  type:
    | "WARDEN"
    | "HUNTER_SPAWN"
    | "REVIVE"
    | "CAPTURE"
    | "CAPTURE_CLASH"
    | "DEATH"
    | "ELIMINATED"
    | string;
  kind?: string;
  tiles?: [number, number][];
  starts?: number;
  pos?: [number, number];
  unit?: number;
  team?: number;
  cause?: string;
  relay?: number;
  relay_id?: number;
  prev_owner?: number | null;
  killer?: number;
}

export interface SimResponse {
  replay: Replay;
  meta: SimMeta;
  eventsByTick: Record<string, MatchEvent[]>;
}

export interface ApiErrorBody {
  error?: {
    code?: string;
    detail?: string;
  };
}

export interface HitMarker {
  tick: number;
  unitId: number;
  teamId: number | null;
  amount: number;
  position: Vec;
  kind: UnitKind;
}
