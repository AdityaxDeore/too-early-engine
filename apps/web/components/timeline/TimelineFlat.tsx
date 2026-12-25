"use client";

import { useEffect, useRef, useState } from "react";
import { NOW_YEAR } from "@/lib/derive";
import { STATUS_DEPTH, type TimelineLayout } from "@/lib/timeline";
import type { BlockerStatus } from "@/lib/types";
import styles from "./Timeline.module.css";

const HEIGHT = 320;
const PAD_X = 24;
const ICE = 150;
const BAND = 92;
const LANE = 16;
const AXIS = HEIGHT - 34;

function Mark({ status, cx, cy, r }: { status: BlockerStatus; cx: number; cy: number; r: number }) {
  if (status === "still_blocked") return <path d={`M${cx} ${cy - r * 1.25}L${cx + r} ${cy}L${cx} ${cy + r * 1.25}L${cx - r} ${cy}Z`} />;
  if (status === "almost") {
    const pts = Array.from({ length: 6 }, (_, i) => {
      const a = (Math.PI / 3) * i - Math.PI / 2;
      return `${cx + r * Math.cos(a)},${cy + r * Math.sin(a)}`;
    });
    return <polygon points={pts.join(" ")} />;
  }
  if (status === "cleared") return <circle cx={cx} cy={cy} r={r} />;
  return <circle cx={cx} cy={cy} r={r * 0.8} />;
}

interface Props {
  layout: TimelineLayout;
  selected: number | null;
  hovered: number | null;
  onSelect: (index: number) => void;
}

/** The same record without WebGL: time across, the ice line through the middle. */
export function TimelineFlat({ layout, selected, hovered, onSelect }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(960);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => {
      if (entry) setW(Math.max(300, Math.round(entry.contentRect.width)));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const { placed, from, to, decades } = layout;
  const x = (year: number) => PAD_X + ((year - from) / (to - from)) * (W - PAD_X * 2);
  const narrow = W < 560;
  const r = narrow ? 6 : 7.5;

  return (
    <div ref={ref} className={styles.flat}>
      <svg className={styles.flatSvg} viewBox={`0 0 ${W} ${HEIGHT}`} aria-hidden="true">
        <rect className={styles.iceBand} x={PAD_X / 2} y={ICE} width={W - PAD_X} height={AXIS - ICE - 10} />
        <line className={styles.iceLine} x1={PAD_X / 2} x2={W - PAD_X / 2} y1={ICE} y2={ICE} />
        {decades
          .filter((_, i) => !narrow || i % 2 === 0)
          .map((d) => (
            <g key={d}>
              <line className={styles.tick} x1={x(d)} x2={x(d)} y1={AXIS - 4} y2={AXIS + 4} />
              <text className={styles.year} x={x(d)} y={AXIS + 22} textAnchor="middle">
                {d}
              </text>
            </g>
          ))}
        <line className={styles.now} x1={x(NOW_YEAR)} x2={x(NOW_YEAR)} y1={12} y2={AXIS} />
        {placed.map((p, i) => {
          const cx = x(p.attempt.year);
          const depth = STATUS_DEPTH[p.status];
          const away = depth >= 0 ? -1 : 1;
          const cy = Math.min(AXIS - 16, Math.max(16, ICE - depth * BAND + away * p.lane * LANE));
          return (
            <g
              key={`${p.attempt.name}-${p.attempt.year}`}
              className={styles.flatMark}
              data-status={p.status}
              data-selected={i === selected || undefined}
              data-hovered={i === hovered || undefined}
              onClick={() => onSelect(i)}
            >
              <line className={styles.stem} x1={cx} x2={cx} y1={ICE} y2={cy} />
              {i === selected && <circle className={styles.halo} cx={cx} cy={cy} r={r + 6} />}
              <Mark status={p.status} cx={cx} cy={cy} r={r} />
            </g>
          );
        })}
      </svg>
    </div>
  );
}
