import type { Playback } from "../lib/playback";
import { CanvasStage } from "../render/CanvasStage";
import type { MatchEvent } from "../types/api";
import type { Replay } from "../types/replay";

interface BoardCanvasProps {
  replay: Replay;
  eventsByTick: Record<string, MatchEvent[]>;
  playback: Playback;
  reducedMotion: boolean;
  ariaLabel: string;
  onProgress?: (state: { tick: number; playing: boolean; completed: boolean }) => void;
  onFinished?: () => void;
}

export function BoardCanvas(props: BoardCanvasProps) {
  return (
    <div className="mx-auto w-full max-w-[min(100%,calc(100dvh-15rem))]">
      <div className="pixel-board aspect-square w-full overflow-hidden p-1.5">
        <CanvasStage {...props} />
      </div>
    </div>
  );
}
