import type { CSSProperties } from "react";
import type { ResultSource } from "@/lib/api";
import { formatInt, formatMs, formatPercent, formatUsd, titleCase } from "@/lib/format";
import type { CostPanel as CostData, TraceStep } from "@/lib/types";
import styles from "./CostPanel.module.css";

const TIER_COPY = { small: "small, tried first", strong: "strong, on escalation", critic: "critic, second opinion" } as const;

interface Props {
  cost: CostData;
  trace: readonly TraceStep[];
  source: ResultSource;
}

/** Every answer shows what it spent, what it saved and where the tokens went. */
export function CostPanel({ cost, trace, source }: Props) {
  const tokens = cost.models.reduce((n, m) => n + m.tokens_in + m.tokens_out, 0);
  const maxStep = Math.max(0, ...trace.map((s) => s.tokens));
  const free = cost.total_cost_usd === 0 && tokens === 0;
  const strongOnly = cost.total_cost_usd + cost.saved_usd;
  const share = strongOnly > 0 ? cost.total_cost_usd / strongOnly : 0;
  const byTier = (["small", "critic", "strong"] as const)
    .map((tier) => ({ tier, tokens: cost.models.filter((m) => m.tier === tier).reduce((n, m) => n + m.tokens_in + m.tokens_out, 0) }))
    .filter((t) => t.tokens > 0);

  return (
    <section className={`container section ${styles.panel}`} aria-labelledby="cost-title">
      <h2 id="cost-title" className="section-head">
        What this answer cost
      </h2>
      <dl className={styles.figures}>
        <div className={styles.total}>
          <dt>Spent</dt>
          <dd className="figure">{formatUsd(cost.total_cost_usd)}</dd>
        </div>
        <div>
          <dt>Saved against strong-only</dt>
          <dd className="figure">{formatUsd(cost.saved_usd)}</dd>
        </div>
        <div>
          <dt>Cache hits</dt>
          <dd className="figure">{formatInt(cost.cache_hits)}</dd>
        </div>
        <div>
          <dt>Latency</dt>
          <dd className="figure">{formatMs(cost.latency_ms)}</dd>
        </div>
      </dl>
      {strongOnly > 0 && (
        <div className={styles.compare}>
          <p className={styles.compareHead}>
            Paid <span className="figure">{formatPercent(share)}</span> of what a strong-model-only run would cost
          </p>
          <div className={styles.compareBar} aria-hidden="true">
            <span className={styles.compareSpent} style={{ "--share": share } as CSSProperties} />
          </div>
          <div className={styles.compareKey}>
            <span>
              Spent <span className="figure">{formatUsd(cost.total_cost_usd)}</span>
            </span>
            <span>
              Strong-only <span className="figure">{formatUsd(strongOnly)}</span>
            </span>
          </div>
        </div>
      )}
      {byTier.length > 1 && (
        <div className={styles.compare}>
          <p className={styles.compareHead}>Tokens by tier, cheapest first</p>
          <div className={styles.tiers}>
            {byTier.map((t) => (
              <span key={t.tier} className={styles.tierSeg} data-tier={t.tier} style={{ flexGrow: t.tokens }}>
                <span className={styles.tierText}>
                  {t.tier} <span className="figure">{formatInt(t.tokens)}</span>
                </span>
              </span>
            ))}
          </div>
        </div>
      )}
      {free && (
        <p className={styles.free}>
          {source === "live"
            ? "No tokens were billed: every step was answered from cache or retrieval."
            : "No model was called. Demo and sample answers are extracted from the seed record, so this run cost nothing."}
        </p>
      )}

      <div className={styles.split}>
        <div className={styles.block}>
          <h3 className={styles.blockTitle}>Models that ran</h3>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Model</th>
                  <th scope="col" className={styles.num}>
                    Tokens in
                  </th>
                  <th scope="col" className={styles.num}>
                    Tokens out
                  </th>
                  <th scope="col" className={styles.num}>
                    Cost
                  </th>
                </tr>
              </thead>
              <tbody>
                {cost.models.map((m) => (
                  <tr key={`${m.name}-${m.tier}`}>
                    <th scope="row">
                      <span className={styles.model}>{m.name}</span>
                      <span className={styles.tier}>{TIER_COPY[m.tier]}</span>
                    </th>
                    <td className={`figure ${styles.num}`}>{formatInt(m.tokens_in)}</td>
                    <td className={`figure ${styles.num}`}>{formatInt(m.tokens_out)}</td>
                    <td className={`figure ${styles.num}`}>{formatUsd(m.cost_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {maxStep > 0 && (
        <div className={styles.block}>
          <h3 className={styles.blockTitle}>Where the tokens went</h3>
          <ul className={styles.steps}>
            {trace.map((s) => (
              <li key={s.step} className={styles.stepRow}>
                <span className={styles.stepName}>{titleCase(s.step)}</span>
                <span className={styles.bar} aria-hidden="true">
                  <span className={styles.barFill} style={{ "--share": maxStep ? s.tokens / maxStep : 0 } as CSSProperties} />
                </span>
                <span className={`figure ${styles.stepFig}`}>
                  {formatInt(s.tokens)} tok, {formatUsd(s.cost_usd)}
                </span>
              </li>
            ))}
          </ul>
        </div>
        )}
      </div>
    </section>
  );
}
