import type { ResultSource } from "@/lib/api";
import { SAMPLE_LABEL } from "@/lib/config";
import styles from "./SourceBanner.module.css";

interface Props {
  source: ResultSource;
  askedIdea: string;
  answeredIdea: string;
  runId: string;
}

/** Says where the answer came from, every time. Sample data is never shown as live. */
export function SourceBanner({ source, askedIdea, answeredIdea, runId }: Props) {
  if (source === "sample") {
    const differs = askedIdea.trim().toLowerCase() !== answeredIdea.toLowerCase();
    return (
      <div className={styles.banner} data-source="sample" role="note">
        <p className={styles.head}>{SAMPLE_LABEL}</p>
        {differs && (
          <p className={styles.note}>
            {askedIdea ? `You asked about “${askedIdea}”. ` : ""}This bundled sample answers “{answeredIdea}” and is not an analysis of your idea.
          </p>
        )}
      </div>
    );
  }
  if (source === "demo") {
    return (
      <div className={styles.banner} data-source="demo" role="note">
        <p className={styles.head}>Demo mode: answered offline from the seed record.</p>
        <p className={styles.note}>No model ran. Steps are extractive, so the cost below is zero by design.</p>
      </div>
    );
  }
  return (
    <p className={styles.live}>
      Live analysis, run <span className="figure">{runId}</span>
    </p>
  );
}
