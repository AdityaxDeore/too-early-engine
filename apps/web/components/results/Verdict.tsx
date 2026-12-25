import type { CSSProperties } from "react";
import { VERDICT_COPY } from "@/lib/derive";
import { formatPercent } from "@/lib/format";
import type { RunStatus, Verdict as VerdictData } from "@/lib/types";
import styles from "./Verdict.module.css";

export function Verdict({ verdict, status }: { verdict: VerdictData; status: RunStatus }) {
  const copy = VERDICT_COPY[verdict.label];
  const confidence = Math.min(1, Math.max(0, verdict.confidence));
  return (
    <div className={styles.verdict}>
      <h2 className={styles.word} data-label={verdict.label}>
        <span className="visually-hidden">Verdict: </span>
        {copy.word}
      </h2>
      <p className={styles.line}>{copy.line}</p>
      <div className={styles.confidence}>
        <p className={styles.confLabel}>
          <span className="figure">{formatPercent(confidence)}</span> confidence
        </p>
        <div
          className={styles.meter}
          role="meter"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(confidence * 100)}
          aria-label="Confidence"
        >
          <span className={styles.fill} style={{ "--value": confidence } as CSSProperties} />
        </div>
      </div>
      <p className={styles.summary}>{verdict.summary}</p>
      <div className={styles.against}>
        <h3 className={styles.againstTitle}>The strongest case against</h3>
        <p>{verdict.counterargument}</p>
      </div>
      {status === "partial" && (
        <p className={styles.partial}>Partial run: a provider failed partway, so some sections may be thin.</p>
      )}
    </div>
  );
}
