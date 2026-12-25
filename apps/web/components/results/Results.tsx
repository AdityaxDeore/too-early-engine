import type { AnalyzeOutcome } from "@/lib/api";
import { Timeline } from "../timeline/Timeline";
import { BlockersBoard } from "./BlockersBoard";
import { BriefSection } from "./BriefSection";
import { Competitors } from "./Competitors";
import { CostPanel } from "./CostPanel";
import { SourceBanner } from "./SourceBanner";
import { Trace } from "./Trace";
import { Verdict } from "./Verdict";
import { WakeConditions } from "./WakeConditions";
import styles from "./Results.module.css";

/** Answer first: verdict and the steps behind it, then cost, the record, blockers, wake conditions, rivals, brief. */
export function Results({ outcome, askedIdea }: { outcome: AnalyzeOutcome; askedIdea: string }) {
  const { result, source } = outcome;
  return (
    <>
      <div className={`container ${styles.answer}`}>
        <SourceBanner source={source} askedIdea={askedIdea} answeredIdea={result.idea} runId={result.run_id} />
        <div className={styles.split}>
          <Verdict verdict={result.verdict} status={result.status} />
          <div className={styles.trace}>
            <h3 className={styles.traceTitle}>How it was decided</h3>
            <Trace steps={result.trace} mode={result.mode} />
          </div>
        </div>
      </div>
      <CostPanel cost={result.cost_panel} trace={result.trace} source={source} />
      <Timeline attempts={result.attempts} blockers={result.blockers} />
      <BlockersBoard blockers={result.blockers} />
      <WakeConditions conditions={result.wake_conditions} idea={result.idea} />
      <Competitors competitors={result.competitors} />
      <BriefSection result={result} source={source} />
    </>
  );
}
