import { BLOCKER_STATUS_COPY } from "@/lib/derive";
import type { PlacedAttempt } from "@/lib/timeline";
import type { Blocker } from "@/lib/types";
import { SourceLink } from "../ui/SourceLink";
import { StatusMark } from "../ui/StatusMark";
import styles from "./Timeline.module.css";

const OUTCOME_COPY = { failed: "Failed", discontinued: "Discontinued", succeeded: "Took hold", unknown: "Outcome unknown" } as const;

export function AttemptDetail({ placed, blockers }: { placed: PlacedAttempt; blockers: readonly Blocker[] }) {
  const a = placed.attempt;
  const own = blockers.filter((b) => b.attempt_name === a.name);
  return (
    <article className={styles.detail} aria-live="polite">
      <p className={`figure ${styles.detailYear}`}>{a.year}</p>
      <h3 className={styles.detailName}>{a.name}</h3>
      <p className={styles.detailMeta}>
        {OUTCOME_COPY[a.outcome]}, {a.type}
      </p>
      <p className={styles.detailSummary}>{a.summary}</p>
      {own.length > 0 && (
        <ul className={styles.detailBlockers}>
          {own.map((b, i) => (
            <li key={`${b.kind}-${i}`}>
              <StatusMark status={b.status} />
              <span>
                <span className={styles.detailKind}>{b.kind}</span> {BLOCKER_STATUS_COPY[b.status].toLowerCase()}
              </span>
            </li>
          ))}
        </ul>
      )}
      <SourceLink href={a.source_url}>{a.source_title || undefined}</SourceLink>
    </article>
  );
}
