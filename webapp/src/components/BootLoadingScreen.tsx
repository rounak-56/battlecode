import { useEffect, useRef, useState } from "react";
import logoArt from "../assets/logos/main_logo.webp";
import landscapeArt from "../assets/illustrations/loading_screen_landscape.webp";
import portraitArt from "../assets/illustrations/loading_screen_portrait.webp";

const MIN_DURATION_MS = 7000;
const MAX_DURATION_MS = 15000;
const HOLD_AT_FULL_MS = 450;
const FADE_OUT_MS = 500;

interface Waypoint {
  at: number;
  value: number;
}

function randomBetween(min: number, max: number): number {
  return min + Math.random() * (max - min);
}

/**
 * Builds an uneven "loading" curve: random chunks of time with random amounts
 * of progress, plus a few near-stalls so it feels like real work is happening.
 * The final waypoint always lands on 100% at the chosen duration.
 */
function buildWaypoints(durationMs: number): Waypoint[] {
  const segments = 10 + Math.floor(Math.random() * 9);
  const timeWeights: number[] = [];
  const valueWeights: number[] = [];

  for (let i = 0; i < segments; i += 1) {
    timeWeights.push(randomBetween(0.35, 1.7));
    // Every so often the bar barely moves, like it hit a slow patch.
    valueWeights.push(Math.random() < 0.22 ? randomBetween(0.02, 0.12) : randomBetween(0.3, 1.4));
  }

  const timeTotal = timeWeights.reduce((sum, weight) => sum + weight, 0);
  const valueTotal = valueWeights.reduce((sum, weight) => sum + weight, 0);

  const points: Waypoint[] = [{ at: 0, value: 0 }];
  let at = 0;
  let value = 0;

  for (let i = 0; i < segments; i += 1) {
    at += (timeWeights[i] / timeTotal) * durationMs;
    value += (valueWeights[i] / valueTotal) * 100;
    const isLast = i === segments - 1;
    points.push({
      at: isLast ? durationMs : Math.min(at, durationMs),
      value: isLast ? 100 : Math.min(value, 98.5),
    });
  }

  return points;
}

function sampleProgress(points: Waypoint[], elapsedMs: number): number {
  for (let i = 1; i < points.length; i += 1) {
    const previous = points[i - 1];
    const next = points[i];
    if (elapsedMs <= next.at) {
      const span = next.at - previous.at || 1;
      const t = Math.min(1, Math.max(0, (elapsedMs - previous.at) / span));
      // Smoothstep gives each chunk a small ease-in/out, so motion hesitates
      // instead of sliding at one constant speed.
      const eased = t * t * (3 - 2 * t);
      return previous.value + (next.value - previous.value) * eased;
    }
  }
  return 100;
}

interface BootLoadingScreenProps {
  onComplete: () => void;
}

export function BootLoadingScreen({ onComplete }: BootLoadingScreenProps) {
  const [progress, setProgress] = useState(0);
  const [leaving, setLeaving] = useState(false);
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const durationMs = randomBetween(MIN_DURATION_MS, MAX_DURATION_MS);
    const points = buildWaypoints(durationMs);
    const startedAt = performance.now();
    const timers: number[] = [];
    let frame = 0;
    let shown = -1;
    let finished = false;

    const tick = (now: number) => {
      const elapsed = now - startedAt;
      const next = Math.floor(sampleProgress(points, elapsed));

      if (next !== shown) {
        shown = next;
        setProgress(next);
      }

      if (elapsed >= durationMs) {
        if (finished) return;
        finished = true;
        setProgress(100);
        timers.push(
          window.setTimeout(() => {
            setLeaving(true);
            timers.push(window.setTimeout(() => onCompleteRef.current(), FADE_OUT_MS));
          }, HOLD_AT_FULL_MS),
        );
        return;
      }

      frame = window.requestAnimationFrame(tick);
    };

    frame = window.requestAnimationFrame(tick);

    return () => {
      window.cancelAnimationFrame(frame);
      timers.forEach((timer) => window.clearTimeout(timer));
      document.body.style.overflow = previousOverflow;
    };
  }, []);

  return (
    <div
      className={`boot-screen${leaving ? " boot-screen-leaving" : ""}`}
      role="status"
      aria-label="Loading the manor"
    >
      <picture className="boot-picture">
        <source media="(orientation: portrait)" srcSet={portraitArt} />
        <img
          src={landscapeArt}
          alt=""
          aria-hidden="true"
          draggable={false}
          className="boot-art"
        />
      </picture>

      <img src={logoArt} alt="Battlecode" draggable={false} className="boot-logo" />

      <div className="boot-bar-area">
        <div
          className="boot-bar-track"
          role="progressbar"
          aria-label="Loading progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progress}
        >
          <div className="boot-bar-fill" style={{ width: `${progress}%` }} />
        </div>
      </div>
    </div>
  );
}
