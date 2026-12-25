// Bundled fallback shown only when the API cannot be reached. The UI always
// labels it as sample data and never presents it as a live answer.
// It is a recorded run of the deterministic demo engine on the seed corpus,
// written by scripts/export_web_fixtures.py: nothing in it is hand-written.
import recorded from "./sample.generated.json";
import type { AnalysisMode, AnalysisResult } from "./types";

export const SAMPLE_IDEA = "smart glasses for navigation";

const SAMPLES = recorded as Record<AnalysisMode, AnalysisResult>;

export function getSample(mode: AnalysisMode): AnalysisResult {
  return structuredClone(SAMPLES[mode]);
}
