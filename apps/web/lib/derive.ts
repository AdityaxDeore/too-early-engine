import type { Attempt, Blocker, BlockerStatus, VerdictLabel, WakeStatus } from "./types";

export const NOW_YEAR = 2026;

export const VERDICT_COPY: Record<VerdictLabel, { word: string; line: string }> = {
  now: { word: "Now.", line: "The blockers that stopped earlier attempts have cleared." },
  almost: { word: "Almost.", line: "Most blockers have thawed; at least one has not." },
  too_early: { word: "Too early.", line: "The blockers that stopped earlier attempts still hold." },
  already_exists: { word: "Already here.", line: "Someone is already doing this and it is working." },
  insufficient_evidence: { word: "Unclear.", line: "There is not enough sourced evidence to call it." },
};

export const BLOCKER_STATUS_ORDER: readonly BlockerStatus[] = ["still_blocked", "almost", "cleared", "unknown"];

export const BLOCKER_STATUS_COPY: Record<BlockerStatus, string> = {
  still_blocked: "Still frozen",
  almost: "Thawing",
  cleared: "Cleared",
  unknown: "Not yet dated",
};

export const WAKE_STATUS_COPY: Record<WakeStatus, string> = {
  unmet: "Not met",
  near: "Near",
  met: "Met",
  unknown: "Unknown",
};

/** Worst status among an attempt's blockers: one frozen blocker keeps the attempt frozen. */
export function attemptStatus(attempt: Attempt, blockers: readonly Blocker[]): BlockerStatus {
  const own = blockers.filter((b) => b.attempt_name === attempt.name).map((b) => b.status);
  if (!own.length) return "unknown";
  for (const status of ["still_blocked", "almost", "unknown"] as const) if (own.includes(status)) return status;
  return "cleared";
}

export function groupBlockers(blockers: readonly Blocker[]): Record<BlockerStatus, Blocker[]> {
  const groups: Record<BlockerStatus, Blocker[]> = { still_blocked: [], almost: [], cleared: [], unknown: [] };
  for (const b of blockers) groups[b.status].push(b);
  return groups;
}

export function yearDomain(attempts: readonly Pick<Attempt, "year">[], now = NOW_YEAR): [number, number] {
  if (!attempts.length) return [now - 10, now];
  const years = attempts.map((a) => a.year);
  return [Math.min(...years), Math.max(now, ...years)];
}

export function sortByYear<T extends { year: number; name: string }>(items: readonly T[]): T[] {
  return [...items].sort((a, b) => a.year - b.year || a.name.localeCompare(b.name));
}

const STOP = new Set(["a", "an", "the", "for", "of", "to", "in", "on", "and", "with", "app", "my", "your", "that", "who", "at", "by"]);

export function words(text: string): string[] {
  return text
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((w) => w.length > 2 && !STOP.has(w));
}

/** Seed rows whose tags or name share a word stem with the query. */
export function matchSeed<T extends { name: string; tags: readonly string[] }>(query: string, rows: readonly T[]): Set<string> {
  const q = words(query);
  const hits = new Set<string>();
  if (!q.length) return hits;
  for (const row of rows) {
    const hay = words([row.name, ...row.tags].join(" "));
    if (q.some((w) => hay.some((h) => h.startsWith(w.slice(0, 5)) || w.startsWith(h.slice(0, 5))))) hits.add(row.name);
  }
  return hits;
}
