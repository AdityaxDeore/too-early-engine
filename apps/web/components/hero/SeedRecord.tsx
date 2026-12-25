"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { NOW_YEAR, matchSeed } from "@/lib/derive";
import { SEED_RECORD, type SeedRow } from "@/lib/seedRecord";
import styles from "./SeedRecord.module.css";

const PAD = 14;
const BASE_PAD = 26;

function shapeFor(row: SeedRow): "drop" | "crystal" | "ring" {
  if (row.outcome === "succeeded") return "drop";
  if (row.outcome === "unknown") return "ring";
  return "crystal";
}

/**
 * The real seed corpus as a strip of years. Each mark is one sourced attempt;
 * marks whose tags share words with the idea being typed light up.
 */
export function SeedRecord({ query }: { query: string }) {
  const ref = useRef<HTMLElement>(null);
  const [W, setW] = useState(1000);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => {
      if (entry) setW(Math.max(280, Math.round(entry.contentRect.width)));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const narrow = W < 640;
  const STEP = narrow ? 9 : 13;
  const R = narrow ? 3 : 4.4;
  const first = Math.min(...SEED_RECORD.map((r) => r.year));
  const last = Math.max(...SEED_RECORD.map((r) => r.year));
  const from = Math.floor(first / 10) * 10;
  const x = (year: number) => PAD + ((year - from) / (NOW_YEAR - from)) * (W - PAD * 2);

  const placed = useMemo(() => {
    const perYear = new Map<number, number>();
    return SEED_RECORD.map((row) => {
      const level = perYear.get(row.year) ?? 0;
      perYear.set(row.year, level + 1);
      return { row, level };
    });
  }, []);
  const maxLevel = Math.max(...placed.map((p) => p.level));
  const baseline = PAD + (maxLevel + 1) * STEP;
  const height = baseline + BASE_PAD;

  const hits = useMemo(() => matchSeed(query, SEED_RECORD), [query]);
  const filtering = query.trim().length > 2;
  const decades: number[] = [];
  for (let d = from; d <= NOW_YEAR; d += 10) decades.push(d);

  return (
    <figure className={styles.record} ref={ref}>
      <svg
        className={styles.chart}
        viewBox={`0 0 ${W} ${height}`}
        role="img"
        aria-label={`Chart of ${SEED_RECORD.length} earlier attempts in the seed record by year, ${first} to ${last}`}
        data-filtering={filtering || undefined}
      >
        <line className={styles.axis} x1={PAD} x2={W - PAD} y1={baseline} y2={baseline} />
        {decades.filter((_, i) => !narrow || i % 2 === 0).map((d) => (
          <g key={d}>
            <line className={styles.tick} x1={x(d)} x2={x(d)} y1={baseline} y2={baseline + 6} />
            <text className={styles.year} x={x(d)} y={baseline + 20} textAnchor="middle">
              {d}
            </text>
          </g>
        ))}
        <line className={styles.now} x1={x(NOW_YEAR)} x2={x(NOW_YEAR)} y1={PAD - 4} y2={baseline} />
        {placed.map(({ row, level }) => {
          const cx = x(row.year);
          const cy = baseline - STEP / 2 - level * STEP - 2;
          const shape = shapeFor(row);
          const lit = filtering && hits.has(row.name);
          return (
            <g key={row.name} className={styles.mark} data-shape={shape} data-lit={lit || undefined}>
              <title>{`${row.year} ${row.name}, ${row.outcome}`}</title>
              {shape === "drop" && <circle cx={cx} cy={cy} r={R} />}
              {shape === "crystal" && <path d={`M${cx} ${cy - R * 1.25}L${cx + R} ${cy}L${cx} ${cy + R * 1.25}L${cx - R} ${cy}Z`} />}
              {shape === "ring" && <circle cx={cx} cy={cy} r={R * 0.8} />}
            </g>
          );
        })}
      </svg>
      <figcaption className={styles.caption}>
        <span>
          {SEED_RECORD.length} sourced attempts in the seed record, {first} to {last}. Diamonds stalled, discs took hold.
        </span>
        <span aria-live="polite" className={styles.count}>
          {filtering ? `${hits.size} share words with your idea` : ""}
        </span>
      </figcaption>
    </figure>
  );
}
