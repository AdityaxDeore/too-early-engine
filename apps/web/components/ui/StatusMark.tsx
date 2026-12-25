import type { BlockerStatus, WakeStatus } from "@/lib/types";

type MarkStatus = BlockerStatus | WakeStatus;

const SHAPE: Record<MarkStatus, "crystal" | "facet" | "drop" | "ring"> = {
  still_blocked: "crystal",
  unmet: "crystal",
  almost: "facet",
  near: "facet",
  cleared: "drop",
  met: "drop",
  unknown: "ring",
};

/** Ice crystal, faceted thaw, round droplet: status is shape and colour, never colour alone. */
export function StatusMark({ status, size = 14 }: { status: MarkStatus; size?: number }) {
  const shape = SHAPE[status];
  return (
    <svg className="mark" data-status={status} width={size} height={size} viewBox="0 0 16 16" aria-hidden="true">
      {shape === "crystal" && <path d="M8 1 14 8 8 15 2 8Z" fill="currentColor" />}
      {shape === "facet" && <path d="M8 1.5 13.6 4.75v6.5L8 14.5 2.4 11.25v-6.5Z" fill="currentColor" />}
      {shape === "drop" && <circle cx="8" cy="8" r="6.5" fill="currentColor" />}
      {shape === "ring" && <circle cx="8" cy="8" r="5.5" fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray="3 2.5" />}
    </svg>
  );
}
