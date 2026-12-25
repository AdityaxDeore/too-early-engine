import { WAKE_STATUS_COPY } from "@/lib/derive";
import type { WakeCondition, WakeStatus } from "@/lib/types";
import { SourceLink } from "../ui/SourceLink";
import { StatusMark } from "../ui/StatusMark";
import { AlertForm } from "./AlertForm";
import styles from "./WakeConditions.module.css";

const STAGES: readonly WakeStatus[] = ["unmet", "near", "met"];

function Track({ status }: { status: WakeStatus }) {
  const reached = STAGES.indexOf(status);
  return (
    <ol className={styles.track} data-status={status} aria-label={`Status: ${WAKE_STATUS_COPY[status]}`}>
      {STAGES.map((stage, i) => (
        <li key={stage} className={styles.stage} data-reached={(reached >= i && reached !== -1) || undefined}>
          <span className={styles.stageLabel}>{WAKE_STATUS_COPY[stage]}</span>
        </li>
      ))}
    </ol>
  );
}

export function WakeConditions({ conditions, idea }: { conditions: readonly WakeCondition[]; idea: string }) {
  const met = conditions.filter((c) => c.status === "met").length;
  return (
    <section className="container section" aria-labelledby="wake-title">
      <h2 id="wake-title" className="section-head">
        What would wake it
      </h2>
      {conditions.length > 0 && (
        <p className="section-lede">
          <span className="figure">{met}</span> of <span className="figure">{conditions.length}</span> measurable conditions met today.
        </p>
      )}
      <div className={styles.layout}>
        {conditions.length ? (
          <ul className={styles.list}>
            {conditions.map((c) => (
              <li key={c.metric} className={styles.row}>
                <div className={styles.what}>
                  <p className={styles.metric}>
                    <StatusMark status={c.status} />
                    {c.metric}
                  </p>
                  <dl className={styles.pair}>
                    <div>
                      <dt>Wakes at</dt>
                      <dd>{c.threshold}</dd>
                    </div>
                    <div>
                      <dt>Now</dt>
                      <dd>{c.current}</dd>
                    </div>
                  </dl>
                  <SourceLink href={c.source_url} />
                </div>
                {c.status === "unknown" ? <p className={styles.unknown}>No dated measure yet</p> : <Track status={c.status} />}
              </li>
            ))}
          </ul>
        ) : (
          <p className={styles.unknown}>No sourced wake conditions came back for this idea.</p>
        )}
        <AlertForm idea={idea} conditions={conditions} />
      </div>
    </section>
  );
}
