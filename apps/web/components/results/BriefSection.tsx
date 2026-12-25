"use client";

import { useState } from "react";
import type { ResultSource } from "@/lib/api";
import { toMarkdown } from "@/lib/markdown";
import type { AnalysisResult, FounderBrief } from "@/lib/types";
import styles from "./BriefSection.module.css";

function slug(text: string): string {
  return (
    text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48) || "brief"
  );
}

function FounderView({ brief }: { brief: FounderBrief }) {
  const x = brief.first_experiment;
  return (
    <div className={styles.founder}>
      <div className={styles.twist}>
        <h3 className={styles.subhead}>The twist</h3>
        <p className={styles.twistText}>{brief.twist}</p>
      </div>
      <div className={styles.lists}>
        {brief.matched_ideas.length > 0 && (
          <div>
            <h3 className={styles.subhead}>Ideas that fit you</h3>
            <ul className={styles.list}>
              {brief.matched_ideas.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          </div>
        )}
        {brief.improvements.length > 0 && (
          <div>
            <h3 className={styles.subhead}>Improvements tied to the evidence</h3>
            <ul className={styles.list}>
              {brief.improvements.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
      <div className={styles.experiment}>
        <h3 className={styles.subhead}>First cheap experiment</h3>
        <dl className={styles.terms}>
          <div>
            <dt>Test</dt>
            <dd>{x.test}</dd>
          </div>
          <div>
            <dt>Who</dt>
            <dd>{x.audience}</dd>
          </div>
          <div>
            <dt>Stop if</dt>
            <dd>{x.kill_criterion}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}

type CopyState = "idle" | "copied" | "failed";

/** Founder brief when there is one, and the whole answer as a one-page markdown brief either way. */
export function BriefSection({ result, source }: { result: AnalysisResult; source: ResultSource }) {
  const [copy, setCopy] = useState<CopyState>("idle");
  const brief = result.founder_brief;

  async function copyMarkdown() {
    try {
      await navigator.clipboard.writeText(toMarkdown(result, source));
      setCopy("copied");
    } catch {
      setCopy("failed");
    }
  }

  function download() {
    const blob = new Blob([toMarkdown(result, source)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `too-early-${slug(result.idea)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section className="container section" aria-labelledby="brief-title">
      <h2 id="brief-title" className="section-head">
        {brief ? "Your founder brief" : "Take the answer with you"}
      </h2>
      {brief && <FounderView brief={brief} />}
      <div className={styles.export}>
        <button type="button" className="btn" onClick={copyMarkdown}>
          Copy as markdown
        </button>
        <button type="button" className="btn-quiet" onClick={download}>
          Download .md
        </button>
        <p className="help" aria-live="polite" data-tone={copy === "failed" ? "error" : undefined}>
          {copy === "copied" ? "Copied. The brief keeps every source link." : copy === "failed" ? "The browser blocked the clipboard. Use the download instead." : ""}
        </p>
      </div>
    </section>
  );
}
