import type { CSSProperties } from "react";
import { formatInt, formatMs, titleCase } from "@/lib/format";
import { STEP_ROLE, traceOrder } from "@/lib/trace";
import type { AnalysisMode, TraceStep } from "@/lib/types";
import styles from "./Trace.module.css";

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
  const seen = new Set(steps.map((s) => s.step));
  const order = traceOrder(steps, mode);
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
                {titleCase(name)} <span className={styles.role}>{STEP_ROLE[name] ?? ""}</span>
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
