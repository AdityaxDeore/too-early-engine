// Mirrors docs/CONTRACTS.md (frozen v1). Change only with the contract.

export type AnalysisMode = "verdict" | "founder";
export type Budget = "low" | "medium" | "high";
export type TimeCommitment = "weeks" | "months";

export interface FounderProfile {
  skills: string[];
  interests: string[];
  budget: Budget;
  time: TimeCommitment;
  location: string;
}

export interface AnalyzeRequest {
  idea: string;
  mode: AnalysisMode;
  budget_usd: number;
  founder_profile?: FounderProfile;
}

export type RunStatus = "complete" | "partial";
export type VerdictLabel = "now" | "almost" | "too_early" | "already_exists" | "insufficient_evidence";

export interface Verdict {
  label: VerdictLabel;
  confidence: number;
  summary: string;
  counterargument: string;
}

export type AttemptType = "startup" | "patent" | "paper" | "product";
export type AttemptOutcome = "failed" | "discontinued" | "succeeded" | "unknown";

export interface Attempt {
  name: string;
  year: number;
  type: AttemptType;
  outcome: AttemptOutcome;
  summary: string;
  source_url: string;
  source_title: string;
}

export type BlockerKind = "battery" | "cost" | "compute" | "law" | "demand" | "distribution" | "tech" | "other";
export type BlockerStatus = "cleared" | "almost" | "still_blocked" | "unknown";

export interface BlockerEvidence {
  metric: string;
  value: string;
  as_of: string;
  source_url: string;
}

export interface Blocker {
  kind: BlockerKind;
  detail: string;
  quote: string | null;
  attempt_name: string;
  status: BlockerStatus;
  /** null when the registry has no dated metric that speaks to this blocker. */
  evidence: BlockerEvidence | null;
}

export type WakeStatus = "met" | "near" | "unmet" | "unknown";

export interface WakeCondition {
  metric: string;
  threshold: string;
  current: string;
  status: WakeStatus;
  source_url: string;
}

export type CompetitorStatus = "live" | "dead" | "close";

export interface Competitor {
  name: string;
  status: CompetitorStatus;
  weakness: string;
  source_url: string;
}

export interface FirstExperiment {
  test: string;
  audience: string;
  kill_criterion: string;
}

export interface FounderBrief {
  matched_ideas: string[];
  improvements: string[];
  twist: string;
  first_experiment: FirstExperiment;
}

export type ModelTier = "small" | "strong" | "critic";

export interface ModelUsage {
  name: string;
  tier: ModelTier;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
}

export interface CostPanel {
  models: ModelUsage[];
  total_cost_usd: number;
  saved_usd: number;
  cache_hits: number;
  latency_ms: number;
}

export type TraceStatus = "ok" | "skipped" | "failed";

export interface TraceStep {
  step: string;
  status: TraceStatus;
  detail: string;
  tokens: number;
  cost_usd: number;
  latency_ms: number;
}

export interface AnalysisResult {
  run_id: string;
  status: RunStatus;
  demo: boolean;
  idea: string;
  mode: AnalysisMode;
  verdict: Verdict;
  attempts: Attempt[];
  blockers: Blocker[];
  wake_conditions: WakeCondition[];
  competitors: Competitor[];
  founder_brief: FounderBrief | null;
  cost_panel: CostPanel;
  trace: TraceStep[];
}

export interface HealthResponse {
  status: "ok";
  demo: boolean;
  db: "sqlite" | "postgres";
}

export interface AlertRequest {
  email: string;
  idea: string;
  wake_condition: string;
}

export interface AlertResponse {
  id: string;
  status: "watching";
}

export type ApiErrorCode = "budget_exceeded" | "rate_limited" | "invalid_input" | "provider_down";

export interface ApiErrorBody {
  error: { code: ApiErrorCode; message: string };
}
