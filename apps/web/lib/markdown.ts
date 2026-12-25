import type { ResultSource } from "./api";
import { BLOCKER_STATUS_COPY, BLOCKER_STATUS_ORDER, VERDICT_COPY, WAKE_STATUS_COPY, groupBlockers, sortByYear } from "./derive";
import { formatDate, formatInt, formatMs, formatPercent, formatUsd } from "./format";
import type { AnalysisResult } from "./types";

const SOURCE_NOTE: Record<ResultSource, string> = {
  live: "Live analysis.",
  demo: "Demo mode: answered offline from seed data with extractive steps.",
  sample: "Sample data, not an analysis of your idea. Start the API for live analysis.",
};

/** A one-page brief: verdict, record, blockers, wake conditions, competitors, founder brief, cost. */
export function toMarkdown(result: AnalysisResult, source: ResultSource): string {
  const v = result.verdict;
  const out: string[] = [];
  out.push(`# Too Early: ${result.idea || "founder match"}`, "", `_${SOURCE_NOTE[source]}_`, "");
  out.push(`## Verdict: ${VERDICT_COPY[v.label].word.replace(/\.$/, "")} (${formatPercent(v.confidence)} confidence)`, "", v.summary, "");
  out.push(`**Strongest case against:** ${v.counterargument}`, "");

  if (result.attempts.length) {
    out.push("## Earlier attempts", "");
    for (const a of sortByYear(result.attempts)) {
      out.push(`- **${a.year} ${a.name}** (${a.type}, ${a.outcome}): ${a.summary} [${a.source_title}](${a.source_url})`);
    }
    out.push("");
  }

  if (result.blockers.length) {
    out.push("## Blockers", "");
    const groups = groupBlockers(result.blockers);
    for (const status of BLOCKER_STATUS_ORDER) {
      if (!groups[status].length) continue;
      out.push(`### ${BLOCKER_STATUS_COPY[status]}`, "");
      for (const b of groups[status]) {
        const e = b.evidence;
        out.push(`- **${b.kind}** (${b.attempt_name}): ${b.detail}`);
        if (b.quote) out.push(`  > ${b.quote}`);
        out.push(
          e
            ? `  Evidence: ${e.metric}, ${e.value}, as of ${formatDate(e.as_of)}. [source](${e.source_url})`
            : "  Evidence: no dated metric on record yet.",
        );
      }
      out.push("");
    }
  }

  if (result.wake_conditions.length) {
    out.push("## Wake conditions", "", "| Metric | Wakes at | Now | Status |", "| --- | --- | --- | --- |");
    for (const w of result.wake_conditions) {
      out.push(`| [${w.metric}](${w.source_url}) | ${w.threshold} | ${w.current} | ${WAKE_STATUS_COPY[w.status]} |`);
    }
    out.push("");
  }

  if (result.competitors.length) {
    out.push("## Competitors", "");
    for (const c of result.competitors) out.push(`- **${c.name}** (${c.status}): ${c.weakness} [source](${c.source_url})`);
    out.push("");
  }

  const brief = result.founder_brief;
  if (brief) {
    out.push("## Founder brief", "");
    if (brief.matched_ideas.length) out.push("**Matched ideas**", "", ...brief.matched_ideas.map((i) => `- ${i}`), "");
    if (brief.improvements.length) out.push("**Improvements**", "", ...brief.improvements.map((i) => `- ${i}`), "");
    out.push(`**Twist:** ${brief.twist}`, "");
    const x = brief.first_experiment;
    out.push("**First experiment**", "", `- Test: ${x.test}`, `- Audience: ${x.audience}`, `- Kill criterion: ${x.kill_criterion}`, "");
  }

  const c = result.cost_panel;
  out.push(
    "## Cost",
    "",
    `Total ${formatUsd(c.total_cost_usd)}, saved ${formatUsd(c.saved_usd)} against strong-only, ${formatInt(c.cache_hits)} cache hits, ${formatMs(c.latency_ms)}.`,
    "",
  );
  out.push(`Run ${result.run_id}`, "");
  return out.join("\n");
}
