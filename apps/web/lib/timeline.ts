import { NOW_YEAR, attemptStatus, sortByYear, yearDomain } from "./derive";
import type { Attempt, Blocker, BlockerStatus } from "./types";

/**
 * Height against the ice line, shared by the flat and depth views:
 * frozen attempts sit under the ice, thawing ones break the surface,
 * cleared ones stand above it.
 */
export const STATUS_DEPTH: Record<BlockerStatus, number> = {
  still_blocked: -1,
  unknown: -0.55,
  almost: -0.08,
  cleared: 1,
};

export interface PlacedAttempt {
  attempt: Attempt;
  /** Position along time, 0 at the first year, 1 at the last (or now). */
  t: number;
  /** 0 for the first mark in a crowded stretch, 1, 2... for the ones behind it. */
  lane: number;
  status: BlockerStatus;
}

export interface TimelineLayout {
  placed: PlacedAttempt[];
  from: number;
  to: number;
  decades: number[];
}

const MIN_GAP = 0.04;

export function layoutTimeline(attempts: readonly Attempt[], blockers: readonly Blocker[], now = NOW_YEAR): TimelineLayout {
  const sorted = sortByYear(attempts);
  const [first, to] = yearDomain(sorted, now);
  const from = Math.min(first, to - 1);
  const span = to - from;
  const lastInLane = new Map<BlockerStatus, number[]>();
  const placed = sorted.map((attempt) => {
    const status = attemptStatus(attempt, blockers);
    const t = (attempt.year - from) / span;
    const lanes = lastInLane.get(status) ?? [];
    let lane = lanes.findIndex((last) => t - last >= MIN_GAP);
    if (lane === -1) lane = lanes.length;
    lanes[lane] = t;
    lastInLane.set(status, lanes);
    return { attempt, t, lane, status };
  });
  return { placed, from, to, decades: decadesBetween(from, to) };
}

export function decadesBetween(from: number, to: number): number[] {
  const out: number[] = [];
  for (let d = Math.ceil(from / 10) * 10; d <= to; d += 10) out.push(d);
  return out;
}
