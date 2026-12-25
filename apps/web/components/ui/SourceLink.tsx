import type { ReactNode } from "react";
import { hostOf, safeHref } from "@/lib/format";

/** Every claim links out. Non-http URLs render as plain text, never as a link. */
export function SourceLink({ href, children }: { href: string; children?: ReactNode }) {
  const safe = safeHref(href);
  const label = children ?? hostOf(href);
  if (!safe) return <span className="source-link">{label}</span>;
  return (
    <a className="source-link" href={safe} target="_blank" rel="noopener noreferrer">
      {label}
      <span className="visually-hidden"> (opens in a new tab)</span>
    </a>
  );
}
