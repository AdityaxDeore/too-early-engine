import type { Competitor } from "@/lib/types";
import { SourceLink } from "../ui/SourceLink";
import styles from "./Competitors.module.css";

const STATUS_COPY = { live: "Live", close: "Close to it", dead: "Dead" } as const;

export function Competitors({ competitors }: { competitors: readonly Competitor[] }) {
  return (
    <section className="container section" aria-labelledby="competitors-title">
      <h2 id="competitors-title" className="section-head">
        Who else is near it, and where they are weak
      </h2>
      {competitors.length ? (
        <ul className={styles.list}>
          {competitors.map((c) => (
            <li key={c.name} className={styles.row}>
              <p className={styles.name}>{c.name}</p>
              <p className={styles.status} data-status={c.status}>
                {STATUS_COPY[c.status]}
              </p>
              <p className={styles.weakness}>{c.weakness}</p>
              <SourceLink href={c.source_url} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="section-lede">No sourced competitors came back for this idea.</p>
      )}
    </section>
  );
}
