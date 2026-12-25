import type { CSSProperties } from "react";
import { formatInt, formatMs, titleCase } from "@/lib/format";
import type { AnalysisMode, TraceStep } from "@/lib/types";
import styles from "./Trace.module.css";

const AGENTS = ["historian", "coroner", "scout", "critic", "judge"] as const;

const ROLE: Record<string, string> = {
  historian: "finds earlier attempts",
  coroner: "names what killed them",
  scout: "dates each blocker today",
  critic: "argues the other side",
  judge: "weighs it and decides",
  founder: "turns it into a brief",
};

interface Props {
  steps: readonly TraceStep[];
  mode: AnalysisMode;
  running?: boolean;
}

/**
 * The agent chain. While a run streams, steps light as their events arrive
 * and the next one waits; once complete, every step shows what it cost.
 */
export function Trace({ steps, mode, running = false }: Props) {
  const expected: string[] = [...AGENTS, ...(mode === "founder" ? ["founder"] : [])];
  const seen = new Set(steps.map((s) => s.step));
  const extra = steps.filter((s) => !expected.includes(s.step)).map((s) => s.step);
  const order = [...expected, ...extra];
  const nextPending = running ? order.find((name) => !seen.has(name)) : undefined;

  return (
    <ol className={styles.trace} aria-label="Agent steps">
      {order.map((name, i) => {
        const step = steps.find((s) => s.step === name);
        const state = step ? step.status : name === nextPending ? "working" : running ? "waiting" : "absent";
        if (state === "absent") return null;
        return (
          <li key={name} className={styles.step} data-state={state} style={{ "--i": i } as CSSProperties}>
            <span className={styles.node} aria-hidden="true" />
            <div className={styles.body}>
              <p className={styles.name}>
                {titleCase(name)} <span className={styles.role}>{ROLE[name] ?? ""}</span>
              </p>
              {step ? (
                <p className={styles.detail}>{step.detail}</p>
              ) : (
                <p className={styles.detail}>{state === "working" ? "Working" : "Waiting"}</p>
              )}
            </div>
            {step && (
              <p className={`figure ${styles.cost}`}>
                {step.status === "ok" ? `${formatInt(step.tokens)} tok, ${formatMs(step.latency_ms)}` : step.status}
              </p>
            )}
          </li>
        );
      })}
    </ol>
  );
}
