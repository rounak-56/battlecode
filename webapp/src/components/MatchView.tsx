import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Playback } from "../lib/playback";
import { prettifyArenaName } from "../data/theme";
import type { SimResponse } from "../types/api";
import { BoardCanvas } from "./BoardCanvas";
import { EventFeed } from "./EventFeed";
import { Hud } from "./Hud";
import { ResultsOverlay } from "./ResultsOverlay";
import { Transport } from "./Transport";

interface MatchViewProps {
  response: SimResponse;
  reducedMotion: boolean;
  onExit: () => void;
  onRerun: () => void;
  initialTick?: number;
}

interface Progress {
  tick: number;
  playing: boolean;
  completed: boolean;
}

export function MatchView({ response, reducedMotion, onExit, onRerun, initialTick }: MatchViewProps) {
  const playback = useMemo(() => {
    const instance = new Playback(response.replay, initialTick === undefined);
    if (initialTick !== undefined) instance.seek(initialTick);
    return instance;
  }, [response, initialTick]);
  const [progress, setProgress] = useState<Progress>({
    tick: playback.displayTick,
    playing: playback.playing,
    completed: playback.completed,
  });
  const [resultsOpen, setResultsOpen] = useState(false);
  const finishTimer = useRef<number | null>(null);

  const sync = useCallback(() => {
    setProgress({ tick: playback.displayTick, playing: playback.playing, completed: playback.completed });
  }, [playback]);

  const handleProgress = useCallback((next: Progress) => {
    setProgress((previous) =>
      previous.tick === next.tick && previous.playing === next.playing && previous.completed === next.completed
        ? previous
        : next,
    );
  }, []);

  const handleFinished = useCallback(() => {
    if (finishTimer.current !== null) window.clearTimeout(finishTimer.current);
    finishTimer.current = window.setTimeout(() => setResultsOpen(true), 650);
  }, []);

  useEffect(
    () => () => {
      if (finishTimer.current !== null) window.clearTimeout(finishTimer.current);
    },
    [],
  );

  const seek = useCallback(
    (tick: number) => {
      playback.pause();
      playback.seek(tick);
      setResultsOpen(false);
      sync();
    },
    [playback, sync],
  );

  const { meta, replay, eventsByTick } = response;
  const total = playback.totalTicks;

  return (
    <main className="relative z-10 mx-auto flex min-h-full w-full max-w-[1440px] flex-col gap-3 px-3 py-3 sm:px-5 lg:h-dvh lg:min-h-0 lg:overflow-hidden">
      <header className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn px-2.5" onClick={onExit}>
          ← Field
        </button>
        <div className="min-w-0 flex-1">
          <p className="label">Battlecode · custom match</p>
          <h1 className="truncate font-display text-xl text-parchment-bright">{prettifyArenaName(meta.arenaName)}</h1>
          <p className="truncate text-[10px] uppercase tracking-wider text-parchment-dim">
            {meta.seats.map((seat) => seat.label).join(" · ")}
          </p>
        </div>
        <div className="panel-inset hidden px-3 py-1.5 text-right sm:block">
          <p className="label">Seed</p>
          <p className="font-mono text-[11px] text-parchment">{meta.seed}</p>
        </div>
        <button type="button" className="btn" onClick={onRerun}>
          New seed
        </button>
      </header>

      <div className="grid min-h-0 grid-cols-1 gap-3 lg:flex-1 lg:grid-cols-[minmax(0,1fr)_340px] lg:grid-rows-[minmax(0,1fr)]">
        <div className="flex min-h-0 min-w-0 flex-col gap-3">
          <BoardCanvas
            replay={replay}
            eventsByTick={eventsByTick}
            playback={playback}
            reducedMotion={reducedMotion}
            ariaLabel={`Replay of a four-team match on ${prettifyArenaName(meta.arenaName)}, currently at tick ${progress.tick} of ${total}. Live details are listed in the chronicle panel.`}
            onProgress={handleProgress}
            onFinished={handleFinished}
          />
          <Transport
            playback={playback}
            eventsByTick={eventsByTick}
            tick={progress.tick}
            playing={progress.playing}
            onSync={sync}
          />
        </div>

        <div className="flex min-h-0 min-w-0 flex-col gap-3 lg:h-full">
          <Hud meta={meta} replay={replay} tick={progress.tick} completed={progress.completed} />
          <EventFeed
            eventsByTick={eventsByTick}
            meta={meta}
            tick={progress.tick}
            follow={progress.playing}
            onSeek={seek}
          />
          <p className="hidden text-right font-mono text-[9px] uppercase tracking-wider text-parchment-dim/50 lg:block">
            {meta.matchId} · {meta.ticks} ticks · {Math.round(meta.simMs)} ms
          </p>
        </div>
      </div>

      {resultsOpen ? (
        <ResultsOverlay
          meta={meta}
          arenaName={prettifyArenaName(meta.arenaName)}
          onRewatch={() => {
            playback.restart();
            setResultsOpen(false);
            sync();
          }}
          onRerun={onRerun}
          onExit={onExit}
        />
      ) : null}
    </main>
  );
}
