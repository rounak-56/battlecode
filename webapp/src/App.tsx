import { useCallback, useEffect, useRef, useState } from "react";
import { ARENA_BY_ID, ARENAS } from "./data/arenas";
import { FIGHTERS } from "./data/fighters";
import { BootLoadingScreen } from "./components/BootLoadingScreen";
import { LoadingCurtain } from "./components/LoadingCurtain";
import { MatchView } from "./components/MatchView";
import { SetupScreen, type SetupState } from "./components/SetupScreen";
import { SimApiError, simulateMatch } from "./lib/api";
import type { SimResponse } from "./types/api";
import { prettifyArenaName } from "./data/theme";
import { useReducedMotion } from "./lib/useReducedMotion";

const MAX_SEED = 2 ** 31 - 1;
const DEFAULT_SEATS = ["v12_universal", "v6", "bot_rusher", "xv2"];

function randomSeed(): number {
  return Math.floor(Math.random() * (MAX_SEED + 1));
}

function defaultSetup(): SetupState {
  const fallbackArena = ARENAS[0]?.id ?? "hollow_manor_default";
  return {
    seats: DEFAULT_SEATS.filter((id) => FIGHTERS.some((fighter) => fighter.id === id)).slice(0, 4),
    arenaId: ARENA_BY_ID.hollow_manor_default ? "hollow_manor_default" : fallbackArena,
    seed: randomSeed(),
  };
}

type Phase = "setup" | "simulating" | "playback";

export default function App() {
  const [booting, setBooting] = useState(true);
  const [setup, setSetup] = useState<SetupState>(defaultSetup);
  const [phase, setPhase] = useState<Phase>("setup");
  const [response, setResponse] = useState<SimResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const reducedMotion = useReducedMotion();

  const run = useCallback(async (state: SetupState) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setError(null);
    setPhase("simulating");
    try {
      const next = await simulateMatch(
        {
          seed: state.seed,
          arenaId: state.arenaId,
          seats: state.seats.map((agentId) => ({ agentId })),
        },
        { signal: controller.signal },
      );
      if (controller.signal.aborted) return;
      setResponse(next);
      setPhase("playback");
    } catch (caught) {
      if (controller.signal.aborted) {
        setPhase("setup");
        return;
      }
      if (caught instanceof SimApiError) {
        setError(caught.code === "SIM_TIMEOUT" ? "The manor took too long — try a lighter field or another arena." : `${caught.code}: ${caught.message}`);
      } else {
        setError("Could not reach the arena server. Is the dev API running?");
      }
      setPhase("setup");
    }
  }, []);

  useEffect(
    () => () => {
      abortRef.current?.abort();
    },
    [],
  );

  const rerun = useCallback(() => {
    const next = { ...setup, seed: randomSeed() };
    setSetup(next);
    void run(next);
  }, [run, setup]);

  const exitToSetup = useCallback(() => {
    abortRef.current?.abort();
    setPhase("setup");
    setResponse(null);
    setError(null);
  }, []);

  return (
    <>
      {booting ? <BootLoadingScreen onComplete={() => setBooting(false)} /> : null}

      {phase === "setup" ? (
        <SetupScreen state={setup} onChange={setSetup} error={error} onRun={() => void run(setup)} />
      ) : null}

      {phase === "simulating" ? (
        <LoadingCurtain
          arenaId={setup.arenaId}
          arenaName={prettifyArenaName(ARENA_BY_ID[setup.arenaId]?.name ?? setup.arenaId)}
          onCancel={() => {
            abortRef.current?.abort();
            setPhase("setup");
          }}
        />
      ) : null}

      {phase === "playback" && response ? (
        <MatchView
          key={`${response.meta.matchId}-${response.meta.seed}-${response.meta.simMs}`}
          response={response}
          reducedMotion={reducedMotion}
          onExit={exitToSetup}
          onRerun={rerun}
        />
      ) : null}
    </>
  );
}
