import { describe, expect, it } from "vitest";
import { attemptStatus, groupBlockers, matchSeed, yearDomain } from "./derive";
import { formatDate, formatMs, formatPercent, formatUsd, hostOf, safeHref } from "./format";
import { toMarkdown } from "./markdown";
import { getSample } from "./sample";
import { traceOrder } from "./trace";
import { SEED_RECORD } from "./seedRecord";
import { createSseParser } from "./sse";
import { decadesBetween, layoutTimeline } from "./timeline";
import type { Attempt, Blocker } from "./types";

const attempt = (name: string, year: number): Attempt => ({
  name,
  year,
  type: "product",
  outcome: "failed",
  summary: "",
  source_url: "https://example.org",
  source_title: name,
});
const blocker = (attempt_name: string, status: Blocker["status"]): Blocker => ({
  kind: "cost",
  detail: "",
  quote: null,
  attempt_name,
  status,
  evidence: { metric: "m", value: "v", as_of: "2024-01-01", source_url: "https://example.org" },
});

describe("sse parser", () => {
  it("joins events split across chunks and skips comments", () => {
    const parse = createSseParser();
    expect(parse(": ping\n\nevent: step\ndata: {\"a\"")).toEqual([]);
    expect(parse(":1}\r\n\r\nevent: result\ndata: x\n\n")).toEqual([
      { event: "step", data: '{"a":1}' },
      { event: "result", data: "x" },
    ]);
  });
});

describe("derive", () => {
  it("keeps an attempt frozen while any of its blockers holds", () => {
    const a = attempt("A", 2000);
    expect(attemptStatus(a, [blocker("A", "cleared"), blocker("A", "still_blocked")])).toBe("still_blocked");
    expect(attemptStatus(a, [blocker("A", "cleared"), blocker("A", "almost")])).toBe("almost");
    expect(attemptStatus(a, [blocker("A", "cleared")])).toBe("cleared");
    expect(attemptStatus(a, [blocker("B", "cleared")])).toBe("unknown");
  });
  it("groups blockers by status", () => {
    const g = groupBlockers([blocker("A", "cleared"), blocker("B", "cleared"), blocker("C", "almost")]);
    expect(g.cleared).toHaveLength(2);
    expect(g.almost).toHaveLength(1);
    expect(g.still_blocked).toHaveLength(0);
  });
  it("stretches the year domain to now", () => {
    expect(yearDomain([{ year: 1990 }, { year: 2010 }], 2026)).toEqual([1990, 2026]);
    expect(yearDomain([], 2026)).toEqual([2016, 2026]);
  });
  it("matches seed rows by shared word stems", () => {
    const hits = matchSeed("smart glasses for navigation", SEED_RECORD);
    expect(hits.has("Google Glass")).toBe(true);
    expect(hits.has("Webvan")).toBe(false);
    expect(matchSeed("a", SEED_RECORD).size).toBe(0);
  });
});

describe("format", () => {
  it("formats money, time, percent and dates", () => {
    expect(formatUsd(0.0123)).toBe("$0.0123");
    expect(formatUsd(2.5)).toBe("$2.50");
    expect(formatMs(840)).toBe("840 ms");
    expect(formatMs(2345)).toBe("2.35 s");
    expect(formatPercent(1.4)).toBe("100%");
    expect(formatDate("2020-10-13")).toBe("13 Oct 2020");
    expect(formatDate("soon")).toBe("soon");
  });
  it("links only http(s) URLs", () => {
    expect(safeHref("javascript:alert(1)")).toBeNull();
    expect(safeHref("https://en.wikipedia.org/wiki/X")).toBe("https://en.wikipedia.org/wiki/X");
    expect(hostOf("https://www.example.org/a")).toBe("example.org");
  });
});

describe("timeline layout", () => {
  it("places attempts along time and stacks close ones into lanes", () => {
    const layout = layoutTimeline([attempt("B", 2000), attempt("A", 2000), attempt("C", 2020)], [], 2020);
    expect(layout.placed.map((p) => p.attempt.name)).toEqual(["A", "B", "C"]);
    expect(layout.placed.map((p) => p.lane)).toEqual([0, 1, 0]);
    expect(layout.placed[0]?.t).toBe(0);
    expect(layout.placed[2]?.t).toBe(1);
    expect(layout.decades).toEqual([2000, 2010, 2020]);
  });
  it("lists decades inside a range", () => {
    expect(decadesBetween(1993, 2026)).toEqual([2000, 2010, 2020]);
  });
});

describe("sample data", () => {
  for (const mode of ["verdict", "founder"] as const) {
    const s = getSample(mode);
    it(`${mode}: is marked demo and sources every claim`, () => {
      expect(s.demo).toBe(true);
      expect(s.mode).toBe(mode);
      expect(s.founder_brief === null).toBe(mode === "verdict");
      for (const a of s.attempts) expect(safeHref(a.source_url)).not.toBeNull();
      for (const b of s.blockers) {
        if (b.evidence) expect(safeHref(b.evidence.source_url)).not.toBeNull();
        expect(s.attempts.some((a) => a.name === b.attempt_name)).toBe(true);
      }
      for (const w of s.wake_conditions) expect(safeHref(w.source_url)).not.toBeNull();
      for (const c of s.competitors) expect(safeHref(c.source_url)).not.toBeNull();
    });
  }
  it("is a recorded engine run with real evidence, not hand-written statuses", () => {
    const s = getSample("verdict");
    expect(s.run_id).toBe("sample-smart-glasses");
    expect(s.trace.map((t) => t.step)).toContain("scout");
    const known = s.blockers.filter((b) => b.status !== "unknown");
    expect(known.length).toBeGreaterThan(0);
    expect(known.every((b) => b.evidence !== null)).toBe(true);
  });
  it("renders blockers without evidence instead of crashing", () => {
    const s = getSample("verdict");
    expect(s.blockers.some((b) => b.evidence === null)).toBe(true);
    expect(toMarkdown(s, "sample")).toContain("no dated metric on record yet");
  });
  it("invents no quotes", () => {
    expect(getSample("verdict").blockers.every((b) => b.quote === null)).toBe(true);
  });
});

describe("markdown brief", () => {
  it("labels sample data and keeps sources", () => {
    const md = toMarkdown(getSample("founder"), "sample");
    expect(md).toContain("Sample data, not an analysis of your idea");
    expect(md).toContain("## Founder brief");
    expect(md).toContain("https://en.wikipedia.org/wiki/Google_Glass");
    expect(md).not.toContain("> null");
  });
  it("omits the founder section in verdict mode", () => {
    expect(toMarkdown(getSample("verdict"), "live")).not.toContain("## Founder brief");
  });
});

describe("trace order", () => {
  const step = (name: string, status: "ok" | "skipped" = "ok", detail = "done") => ({
    step: name, status, detail, tokens: 0, cost_usd: 0, latency_ms: 0,
  });
  it("follows the engine DAG and hides steps the run never needed", () => {
    const steps = [
      step("matchmaker", "skipped", "skipped: condition not met"),
      step("retrieve"), step("historian"), step("coroner"), step("scout"), step("critic"), step("judge"),
    ];
    expect(traceOrder(steps, "verdict")).toEqual(["retrieve", "historian", "coroner", "scout", "critic", "judge"]);
  });
  it("keeps founder agents in founder mode and a step that skipped for a real reason", () => {
    const order = traceOrder([step("innovator", "skipped", "no recorded weaknesses to improve on")], "founder");
    expect(order[0]).toBe("matchmaker");
    expect(order).toContain("innovator");
    expect(order).toContain("experiment_coach");
  });
  it("puts unknown steps from a newer engine last", () => {
    expect(traceOrder([step("judge"), step("verifier")], "verdict").at(-1)).toBe("verifier");
  });
});
