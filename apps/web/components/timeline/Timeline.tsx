"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import { layoutTimeline } from "@/lib/timeline";
import type { Attempt, Blocker, BlockerStatus } from "@/lib/types";
import { StatusMark } from "../ui/StatusMark";
import { AttemptDetail } from "./AttemptDetail";
import { TimelineFlat } from "./TimelineFlat";
import styles from "./Timeline.module.css";

const TimelineDepth = dynamic(() => import("./TimelineDepth").then((m) => m.TimelineDepth), { ssr: false });

const LEGEND: readonly { status: BlockerStatus; label: string }[] = [
  { status: "cleared", label: "Above the ice: every blocker cleared" },
  { status: "almost", label: "Breaking through: a blocker is thawing" },
  { status: "still_blocked", label: "Under the ice: a blocker still holds" },
  { status: "unknown", label: "Not dated yet" },
];

type View = "flat" | "depth";

function canUseWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

/**
 * Earlier attempts along time, each held at the depth its blockers leave it:
 * frozen under the ice, breaking through, or clear above it. The list is the
 * keyboard and screen-reader control; the drawing follows it.
 */
export function Timeline({ attempts, blockers }: { attempts: readonly Attempt[]; blockers: readonly Blocker[] }) {
  const layout = useMemo(() => layoutTimeline(attempts, blockers), [attempts, blockers]);
  const [selected, setSelected] = useState<number | null>(layout.placed.length ? 0 : null);
  const [hovered, setHovered] = useState<number | null>(null);
  const [view, setView] = useState<View>("flat");
  const [depthOk, setDepthOk] = useState(false);

  useEffect(() => {
    const ok = canUseWebGL();
    setDepthOk(ok);
    // Depth earns its place on wider screens; phones start flat and can switch.
    const roomy = window.matchMedia("(min-width: 40rem)").matches;
    if (ok && roomy && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) setView("depth");
  }, []);

  if (!layout.placed.length) {
    return (
      <section className="container section" aria-labelledby="record-title">
        <h2 id="record-title" className="section-head">
          Who tried it before
        </h2>
        <p className="section-lede">No sourced attempts came back for this idea. Unsourced ones are dropped, not guessed.</p>
      </section>
    );
  }

  const current = selected === null ? undefined : layout.placed[selected];
  const peek = layout.placed[hovered ?? selected ?? -1];

  return (
    <section className="container section" aria-labelledby="record-title">
      <div className={styles.head}>
        <h2 id="record-title" className="section-head">
          Who tried it before, and how deep they are frozen
        </h2>
        {depthOk && (
          <div className={styles.views} role="group" aria-label="Timeline view">
            <button type="button" className="btn-quiet" aria-pressed={view === "depth"} onClick={() => setView("depth")}>
              Depth
            </button>
            <button type="button" className="btn-quiet" aria-pressed={view === "flat"} onClick={() => setView("flat")}>
              Flat
            </button>
          </div>
        )}
      </div>

      <div className={styles.stage} data-view={view}>
        {view === "depth" ? (
          <TimelineDepth layout={layout} selected={selected} hovered={hovered} onSelect={setSelected} onHover={setHovered} onFail={() => setView("flat")} />
        ) : (
          <TimelineFlat layout={layout} selected={selected} hovered={hovered} onSelect={setSelected} />
        )}
        {peek && (
          <p className={styles.peek} aria-hidden="true">
            <span className="figure">{peek.attempt.year}</span> {peek.attempt.name}
          </p>
        )}
        {view === "depth" && (
          <p className={styles.hint} aria-hidden="true">
            Drag to turn, tap a mark to open it
          </p>
        )}
      </div>

      <ul className={styles.legend}>
        {LEGEND.map((l) => (
          <li key={l.status}>
            <StatusMark status={l.status} />
            {l.label}
          </li>
        ))}
      </ul>

      <div className={styles.split}>
        <ol className={styles.list} aria-label="Earlier attempts by year">
          {layout.placed.map((p, i) => (
            <li key={`${p.attempt.name}-${p.attempt.year}`}>
              <button
                type="button"
                className={styles.item}
                aria-pressed={i === selected}
                data-hovered={i === hovered || undefined}
                onClick={() => setSelected(i)}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(i)}
                onBlur={() => setHovered(null)}
              >
                <span className={`figure ${styles.itemYear}`}>{p.attempt.year}</span>
                <span className={styles.itemName}>{p.attempt.name}</span>
                <StatusMark status={p.status} />
              </button>
            </li>
          ))}
        </ol>
        {current && <AttemptDetail placed={current} blockers={blockers} />}
      </div>
    </section>
  );
}
