import type { AnalysisMode, TraceStep } from "./types";

/** The engine's DAG order (packages/engine/too_early_engine/pipeline.py). */
const VERDICT_STEPS = ["retrieve", "historian", "coroner", "scout", "critic", "judge"] as const;
const FOUNDER_STEPS = [
  "matchmaker",
  "retrieve",
  "historian",
  "coroner",
  "competitor_analyst",
  "scout",
  "critic",
  "innovator",
  "judge",
  "experiment_coach",
] as const;

export const STEP_ROLE: Record<string, string> = {
  matchmaker: "matches old ideas to you",
  retrieve: "pulls matching records",
  historian: "finds earlier attempts",
  coroner: "names what killed them",
  competitor_analyst: "finds who is near it",
  scout: "dates each blocker today",
  critic: "argues the other side",
  innovator: "turns a cleared blocker into a twist",
  judge: "weighs it and decides",
  experiment_coach: "designs the first cheap test",
};

/** A step the run never needed (e.g. founder agents in verdict mode, critic at high confidence). */
export function notNeeded(step: TraceStep): boolean {
  return step.status === "skipped" && step.detail.startsWith("skipped: condition not met");
}

/** Step names to show, in engine order; unknown steps from a newer engine go last. */
export function traceOrder(steps: readonly TraceStep[], mode: AnalysisMode): string[] {
  const expected: string[] = [...(mode === "founder" ? FOUNDER_STEPS : VERDICT_STEPS)];
  const hidden = new Set(steps.filter(notNeeded).map((s) => s.step));
  const extra = steps.map((s) => s.step).filter((name) => !expected.includes(name));
  return [...expected, ...extra].filter((name) => !hidden.has(name));
}
