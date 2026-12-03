import { useState } from "react";
import { FIGHTERS } from "../data/fighters";
import { SEAT_NAMES } from "../data/theme";
import { ArenaPicker } from "./ArenaPicker";
import { FighterPicker } from "./FighterPicker";
import { SeatSlot } from "./SeatSlot";

export interface SetupState {
  seats: string[];
  arenaId: string;
  seed: number;
}

interface SetupScreenProps {
  state: SetupState;
  onChange: (next: SetupState) => void;
  error: string | null;
  onRun: () => void;
}

const MAX_SEED = 2 ** 31 - 1;

function randomSeed(): number {
  return Math.floor(Math.random() * (MAX_SEED + 1));
}

function randomFighter(): string {
  return FIGHTERS[Math.floor(Math.random() * FIGHTERS.length)].id;
}

export function SetupScreen({ state, onChange, error, onRun }: SetupScreenProps) {
  const [picking, setPicking] = useState<number | null>(null);
  const seedValid = Number.isInteger(state.seed) && state.seed >= 0 && state.seed <= MAX_SEED;

  const setSeat = (seat: number, agentId: string) => {
    const seats = [...state.seats];
    seats[seat] = agentId;
    onChange({ ...state, seats });
    setPicking(null);
  };

  const randomizeRoster = () => {
    onChange({ ...state, seats: state.seats.map(() => randomFighter()) });
  };

  const mirrorHalves = () => {
    const [a, b] = state.seats;
    onChange({ ...state, seats: [a, b, a, b] });
  };

  return (
    <main className="relative z-10 mx-auto flex min-h-full w-full max-w-6xl flex-col gap-5 px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="label">Battlecode · A memento arena</p>
          <h1 className="mt-1 font-display text-3xl text-parchment-bright sm:text-4xl">Hollow Manor</h1>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-parchment-dim">
            Four banners, two units each. Claim relays, drink flux, outlast the Warden's hazards — then watch the
            deterministic replay unfold.
          </p>
        </div>
        <div className="panel-inset px-4 py-3 text-right">
          <p className="label">Roster</p>
          <p className="font-display text-sm text-parchment">15 agents · 4 kit bots</p>
          <p className="mt-0.5 text-[10px] uppercase tracking-widest text-parchment-dim">Duplicates allowed</p>
        </div>
      </header>

      {error ? (
        <div role="alert" className="rounded-lg border border-blood/50 bg-blood/10 px-4 py-3 text-sm text-[#f0aaa6]">
          {error}
        </div>
      ) : null}

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
        <section className="panel flex min-w-0 flex-col gap-4 p-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="label">The Field</p>
              <h2 className="font-display text-lg text-parchment-bright">Four seats</h2>
            </div>
            <span className="label">{SEAT_NAMES.join(" · ")}</span>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            {state.seats.map((agentId, seat) => (
              <SeatSlot key={seat} seat={seat} agentId={agentId} onOpen={() => setPicking(seat)} />
            ))}
          </div>

          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn" onClick={randomizeRoster}>
              Randomize roster
            </button>
            <button type="button" className="btn" onClick={mirrorHalves}>
              Mirror halves
            </button>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label htmlFor="seed" className="label">
                Seed
              </label>
              <button
                type="button"
                className="font-display text-[10px] uppercase tracking-widest text-parchment-dim hover:text-parchment"
                onClick={() => onChange({ ...state, seed: randomSeed() })}
              >
                Roll seed
              </button>
            </div>
            <div className="mt-1 flex gap-2">
              <input
                id="seed"
                type="number"
                min={0}
                max={MAX_SEED}
                step={1}
                value={Number.isFinite(state.seed) ? state.seed : ""}
                onChange={(event) =>
                  onChange({ ...state, seed: event.target.value === "" ? Number.NaN : Number(event.target.value) })
                }
                className={`panel-inset w-full px-3 py-2 font-mono text-sm text-parchment-bright outline-none focus:border-ember/50 ${
                  seedValid ? "" : "border-blood/60"
                }`}
                aria-invalid={!seedValid}
              />
              <button
                type="button"
                className="btn shrink-0"
                onClick={() => onChange({ ...state, seed: randomSeed() })}
                aria-label="Randomize seed"
              >
                ✦
              </button>
            </div>
            <p className="mt-1 text-[10px] text-parchment-dim">
              {seedValid ? "Same seed, field, and arena reproduce the exact same match." : `Enter an integer from 0 to ${MAX_SEED.toLocaleString("en-US")}.`}
            </p>
          </div>

          <button type="button" className="btn btn-primary w-full py-3 text-xs" disabled={!seedValid} onClick={onRun}>
            Enter the manor
          </button>
          <p className="text-center text-[10px] text-parchment-dim">
            The match runs on the arena server, then plays back here. Heavy agents can take a few seconds.
          </p>
        </section>

        <ArenaPicker arenaId={state.arenaId} onSelect={(arenaId) => onChange({ ...state, arenaId })} />
      </div>

      <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-white/5 pt-3 text-[10px] uppercase tracking-widest text-parchment-dim">
        <span>Simulator v1 · replay schema 8</span>
        <span>Built on the original competition harness</span>
      </footer>

      {picking !== null ? (
        <FighterPicker
          seat={picking}
          selected={state.seats[picking]}
          onSelect={(agentId) => setSeat(picking, agentId)}
          onClose={() => setPicking(null)}
        />
      ) : null}
    </main>
  );
}
