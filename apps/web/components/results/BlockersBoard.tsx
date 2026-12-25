"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useRef } from "react";
import { BLOCKER_STATUS_COPY, BLOCKER_STATUS_ORDER, groupBlockers } from "@/lib/derive";
import { formatDate } from "@/lib/format";
import type { Blocker } from "@/lib/types";
import { SourceLink } from "../ui/SourceLink";
import { StatusMark } from "../ui/StatusMark";
import styles from "./BlockersBoard.module.css";

gsap.registerPlugin(useGSAP, ScrollTrigger);

function BlockerItem({ blocker }: { blocker: Blocker }) {
  const e = blocker.evidence;
  return (
    <li className={styles.item} data-thaw-item>
      <p className={styles.kind}>
        {blocker.kind} <span className={styles.from}>stopped {blocker.attempt_name}</span>
      </p>
      <p className={styles.detail}>{blocker.detail}</p>
      {blocker.quote ? (
        <blockquote className={styles.quote}>{blocker.quote}</blockquote>
      ) : (
        <p className={styles.noQuote}>No verbatim quote on record.</p>
      )}
      {e ? (
        <div className={styles.evidence}>
          <p className={styles.metric}>{e.metric}</p>
          <p className={styles.value}>{e.value}</p>
          <p className={styles.asOf}>
            <time dateTime={e.as_of}>as of {formatDate(e.as_of)}</time>
            <SourceLink href={e.source_url} />
          </p>
        </div>
      ) : (
        <p className={styles.noQuote}>No dated metric on record for this blocker yet.</p>
      )}
    </li>
  );
}

/** Frozen, thawing, cleared: each blocker with the dated evidence for where it stands. */
export function BlockersBoard({ blockers }: { blockers: readonly Blocker[] }) {
  const boardRef = useRef<HTMLDivElement>(null);

  // The page's one orchestrated moment: the board thaws in order, frozen
  // column first, cleared last. Content is visible without script and
  // under reduced motion; only motion-allowed browsers start it hidden.
  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap
          .timeline({ scrollTrigger: { trigger: boardRef.current, start: "top 78%", once: true } })
          .from("[data-thaw-rule]", { scaleX: 0, duration: 0.7, stagger: 0.32, ease: "power3.out" })
          .from("[data-thaw-item]", { autoAlpha: 0, y: 14, duration: 0.5, stagger: 0.07, ease: "power2.out" }, 0.2);
      });
    },
    { scope: boardRef, dependencies: [blockers] },
  );

  const groups = groupBlockers(blockers);
  const columns = BLOCKER_STATUS_ORDER.filter((s) => s !== "unknown" || groups.unknown.length);
  return (
    <section className="container section" aria-labelledby="blockers-title">
      <h2 id="blockers-title" className="section-head">
        What stopped them, and whether it still does
      </h2>
      {blockers.length === 0 ? (
        <p className="section-lede">No sourced blockers came back for this idea. Unsourced reasons are dropped, not guessed.</p>
      ) : (
        <div ref={boardRef} className={styles.board} data-cols={columns.length}>
          {columns.map((status) => (
            <div key={status} className={styles.column} data-status={status}>
              <span className={styles.rule} data-thaw-rule aria-hidden="true" />
              <h3 className={styles.colHead}>
                <StatusMark status={status} size={16} />
                {BLOCKER_STATUS_COPY[status]}
                <span className={`figure ${styles.count}`}>{groups[status].length}</span>
              </h3>
              {groups[status].length ? (
                <ul className={styles.list}>
                  {groups[status].map((b, i) => (
                    <BlockerItem key={`${b.attempt_name}-${b.kind}-${i}`} blocker={b} />
                  ))}
                </ul>
              ) : (
                <p className={styles.empty}>None here.</p>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
