// Bundled fallback shown only when the API cannot be reached. It is always
// labelled as sample data in the UI and never presented as a live answer.
// Attempts and blocker details come from data/seed/attempts.json (Wikipedia
// sourced). Quotes stay null: none were verified verbatim. Statuses, the
// verdict and the brief are illustrative judgements over those sources.
import type { AnalysisMode, AnalysisResult, FounderBrief } from "./types";

const GLASS = "https://en.wikipedia.org/wiki/Google_Glass";
const HOLOLENS = "https://en.wikipedia.org/wiki/Microsoft_HoloLens";
const MAGIC_LEAP = "https://en.wikipedia.org/wiki/Magic_Leap";
const QUEST_2 = "https://en.wikipedia.org/wiki/Meta_Quest_2";

export const SAMPLE_IDEA = "smart glasses for navigation";

const SAMPLE_BRIEF: FounderBrief = {
  matched_ideas: [
    "Glanceable walking directions on lightweight, camera-free glasses",
    "Heads-up pick routes for warehouse staff",
  ],
  improvements: [
    "Leave the camera out: the privacy objection that followed Glass has no dated sign of clearing.",
    "Price under $400, the range where standalone headsets started to sell (Meta Quest 2 launched at $299).",
  ],
  twist:
    "Cost cleared when a $299 standalone headset sold at scale; a camera-free pair sidesteps the one blocker still frozen.",
  first_experiment: {
    test: "Ten riders use phone-tethered glanceable arrows for one commute each, then choose between it and phone directions.",
    audience: "Cyclists and delivery riders in one city",
    kill_criterion: "Fewer than 6 of 10 pick the glasses on day two.",
  },
};

const BASE: AnalysisResult = {
  run_id: "sample-smart-glasses",
  status: "complete",
  demo: true,
  idea: SAMPLE_IDEA,
  mode: "verdict",
  verdict: {
    label: "almost",
    confidence: 0.62,
    summary:
      "Price, the blocker behind Glass, HoloLens and Magic Leap, has cleared for head-worn devices. Display field of view is close. Public comfort with camera glasses has no dated evidence of change.",
    counterargument:
      "Phones already give turn-by-turn directions for free, so glasses must beat a device everyone carries, not just exist.",
  },
  attempts: [
    {
      name: "Sega VR",
      year: 1993,
      type: "product",
      outcome: "failed",
      summary: "Virtual reality headset for the Sega Genesis announced in 1993 and never released.",
      source_url: "https://en.wikipedia.org/wiki/Sega_VR",
      source_title: "Sega VR - Wikipedia",
    },
    {
      name: "Nintendo Virtual Boy",
      year: 1995,
      type: "product",
      outcome: "discontinued",
      summary:
        "Stereoscopic 3D console with a red monochrome display; discontinued within about a year after poor sales.",
      source_url: "https://en.wikipedia.org/wiki/Virtual_Boy",
      source_title: "Virtual Boy - Wikipedia",
    },
    {
      name: "Google Glass",
      year: 2013,
      type: "product",
      outcome: "discontinued",
      summary:
        "Head-mounted display with camera sold to 'Explorers' for about $1,500. Consumer sales stopped in 2015; an enterprise edition continued until Google ended it in 2023.",
      source_url: GLASS,
      source_title: "Google Glass - Wikipedia",
    },
    {
      name: "Microsoft HoloLens",
      year: 2016,
      type: "product",
      outcome: "discontinued",
      summary:
        "Untethered mixed-reality headset aimed at developers and enterprise. Microsoft ended HoloLens 2 production in 2024.",
      source_url: HOLOLENS,
      source_title: "Microsoft HoloLens - Wikipedia",
    },
    {
      name: "Magic Leap One",
      year: 2018,
      type: "product",
      outcome: "discontinued",
      summary:
        "Heavily funded consumer AR headset that sold far below expectations; the company later refocused on enterprise customers.",
      source_url: MAGIC_LEAP,
      source_title: "Magic Leap - Wikipedia",
    },
    {
      name: "Meta Quest 2",
      year: 2020,
      type: "product",
      outcome: "succeeded",
      summary: "Standalone VR headset at a consumer price; the best-selling VR headset of its generation.",
      source_url: QUEST_2,
      source_title: "Meta Quest 2 - Wikipedia",
    },
  ],
  blockers: [
    {
      kind: "cost",
      detail: "Explorer Edition price of about $1,500 kept it out of mainstream reach.",
      quote: null,
      attempt_name: "Google Glass",
      status: "cleared",
      evidence: {
        metric: "Standalone head-worn device launch price",
        value: "$299 (Meta Quest 2)",
        as_of: "2020-10-13",
        source_url: QUEST_2,
      },
    },
    {
      kind: "cost",
      detail: "Launch price of about $2,300 for a developer-grade device.",
      quote: null,
      attempt_name: "Magic Leap One",
      status: "cleared",
      evidence: {
        metric: "Standalone head-worn device launch price",
        value: "$299 (Meta Quest 2)",
        as_of: "2020-10-13",
        source_url: QUEST_2,
      },
    },
    {
      kind: "tech",
      detail: "Narrow holographic field of view and bulky form factor.",
      quote: null,
      attempt_name: "Microsoft HoloLens",
      status: "almost",
      evidence: {
        metric: "AR headset diagonal field of view",
        value: "52° (HoloLens 2)",
        as_of: "2019-11-07",
        source_url: HOLOLENS,
      },
    },
    {
      kind: "demand",
      detail: "Privacy backlash over the always-on camera; some venues banned wearers.",
      quote: null,
      attempt_name: "Google Glass",
      status: "still_blocked",
      evidence: {
        metric: "Latest dated signal on camera-glasses acceptance",
        value: "Consumer Explorer sales ended",
        as_of: "2015-01-15",
        source_url: GLASS,
      },
    },
  ],
  wake_conditions: [
    {
      metric: "Standalone head-worn device price",
      threshold: "Under $400 at launch",
      current: "$299 (Meta Quest 2, 2020)",
      status: "met",
      source_url: QUEST_2,
    },
    {
      metric: "AR display field of view",
      threshold: "70° diagonal or wider",
      current: "52° (HoloLens 2, 2019)",
      status: "near",
      source_url: HOLOLENS,
    },
    {
      metric: "Venues allowing camera glasses",
      threshold: "No notable bans for a year",
      current: "No dated measure on record",
      status: "unknown",
      source_url: GLASS,
    },
  ],
  competitors: [
    {
      name: "Meta Quest 2",
      status: "live",
      weakness: "A VR headset, not glasses: it covers the eyes, so it cannot guide someone walking.",
      source_url: QUEST_2,
    },
    {
      name: "Magic Leap",
      status: "close",
      weakness: "Refocused on enterprise customers after weak consumer sales.",
      source_url: MAGIC_LEAP,
    },
    {
      name: "Microsoft HoloLens",
      status: "dead",
      weakness: "Thousands of dollars per headset limited it to enterprise pilots; production ended in 2024.",
      source_url: HOLOLENS,
    },
  ],
  founder_brief: null,
  cost_panel: {
    models: [{ name: "demo-extractive", tier: "small", tokens_in: 0, tokens_out: 0, cost_usd: 0 }],
    total_cost_usd: 0,
    saved_usd: 0,
    cache_hits: 0,
    latency_ms: 0,
  },
  trace: [
    { step: "historian", status: "ok", detail: "Matched 6 seed attempts by tag.", tokens: 0, cost_usd: 0, latency_ms: 0 },
    { step: "coroner", status: "ok", detail: "Pulled 4 sourced blockers; quotes left empty.", tokens: 0, cost_usd: 0, latency_ms: 0 },
    { step: "scout", status: "ok", detail: "Dated each blocker against a sourced metric.", tokens: 0, cost_usd: 0, latency_ms: 0 },
    { step: "critic", status: "ok", detail: "Wrote the strongest case against.", tokens: 0, cost_usd: 0, latency_ms: 0 },
    { step: "judge", status: "ok", detail: "Weighed cleared against open blockers.", tokens: 0, cost_usd: 0, latency_ms: 0 },
  ],
};

export function getSample(mode: AnalysisMode): AnalysisResult {
  if (mode === "verdict") return BASE;
  return {
    ...BASE,
    mode,
    founder_brief: SAMPLE_BRIEF,
    trace: [
      ...BASE.trace,
      { step: "founder", status: "ok", detail: "Turned the cleared blocker into a brief.", tokens: 0, cost_usd: 0, latency_ms: 0 },
    ],
  };
}
