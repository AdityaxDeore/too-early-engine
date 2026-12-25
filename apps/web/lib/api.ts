import { API_URL } from "./config";
import { getSample } from "./sample";
import { createSseParser } from "./sse";
import type {
  AlertRequest,
  AlertResponse,
  AnalysisResult,
  AnalyzeRequest,
  ApiErrorBody,
  HealthResponse,
  TraceStep,
} from "./types";

/** live: real models ran. demo: the API answered from seed data. sample: the API was unreachable. */
export type ResultSource = "live" | "demo" | "sample";

export interface AnalyzeOutcome {
  result: AnalysisResult;
  source: ResultSource;
}

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface AnalyzeOptions {
  signal?: AbortSignal;
  onStep?: (step: TraceStep) => void;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
}

export function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** The host could not be reached at all: the only case that may fall back to sample data. */
class Unreachable extends Error {}

function isUnreachable(error: unknown): boolean {
  return error instanceof Unreachable;
}

/** fetch rejects with a TypeError on network failure. Calls it unbound: browsers reject fetch with a foreign `this`. */
async function send(fetchImpl: typeof fetch, url: string, init: RequestInit): Promise<Response> {
  const call = fetchImpl;
  try {
    return await call(url, init);
  } catch (error) {
    if (isAbort(error)) throw error;
    if (error instanceof TypeError) throw new Unreachable(error.message);
    throw error;
  }
}

export function isAnalysisResult(value: unknown): value is AnalysisResult {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.run_id === "string" &&
    typeof v.verdict === "object" &&
    v.verdict !== null &&
    Array.isArray(v.attempts) &&
    Array.isArray(v.blockers) &&
    Array.isArray(v.wake_conditions) &&
    Array.isArray(v.competitors) &&
    Array.isArray(v.trace) &&
    typeof v.cost_panel === "object" &&
    v.cost_panel !== null
  );
}

async function toApiError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as Partial<ApiErrorBody>;
    if (body.error?.code) return new ApiError(body.error.code, body.error.message, res.status);
  } catch {
    // body was not JSON; fall through to a generic error
  }
  return new ApiError("http_error", `The API answered ${res.status}.`, res.status);
}

function outcome(result: AnalysisResult): AnalyzeOutcome {
  return { result, source: result.demo ? "demo" : "live" };
}

async function viaStream(req: AnalyzeRequest, opts: Required<Pick<AnalyzeOptions, "fetchImpl" | "baseUrl">> & AnalyzeOptions) {
  const res = await send(opts.fetchImpl, `${opts.baseUrl}/v1/analyze/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(req),
    signal: opts.signal,
  });
  if (!res.ok) throw await toApiError(res);
  if (!res.body || !res.headers.get("content-type")?.includes("text/event-stream")) {
    throw new ApiError("no_stream", "The API did not stream.", res.status);
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  const parse = createSseParser();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    for (const ev of parse(value)) {
      const data: unknown = JSON.parse(ev.data);
      if (ev.event === "step") opts.onStep?.(data as TraceStep);
      else if (ev.event === "result" && isAnalysisResult(data)) return outcome(data);
      else if (ev.event === "error") {
        const body = data as Partial<ApiErrorBody>;
        throw new ApiError(body.error?.code ?? "provider_down", body.error?.message ?? "The run failed.", 200);
      }
    }
  }
  throw new ApiError("no_stream", "The stream closed before a result.", res.status);
}

async function viaPost(req: AnalyzeRequest, opts: Required<Pick<AnalyzeOptions, "fetchImpl" | "baseUrl">> & AnalyzeOptions) {
  const res = await send(opts.fetchImpl, `${opts.baseUrl}/v1/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
    signal: opts.signal,
  });
  if (!res.ok) throw await toApiError(res);
  const data: unknown = await res.json();
  if (!isAnalysisResult(data)) throw new ApiError("bad_shape", "The API answered in an unexpected shape.", res.status);
  return outcome(data);
}

/**
 * Streams the run when the API supports it, falls back to the plain POST,
 * and only when the API cannot be reached returns the bundled sample.
 * Errors the API reports (budget, rate limit, bad input) are thrown, never
 * papered over with sample data.
 */
export async function analyze(req: AnalyzeRequest, options: AnalyzeOptions = {}): Promise<AnalyzeOutcome> {
  const opts = { ...options, fetchImpl: options.fetchImpl ?? fetch, baseUrl: options.baseUrl ?? API_URL };
  try {
    return await viaStream(req, opts);
  } catch (error) {
    if (isAbort(error)) throw error;
    if (isUnreachable(error)) return { result: getSample(req.mode), source: "sample" };
    const streamMissing = error instanceof ApiError && (error.code === "no_stream" || error.status === 404 || error.status === 405);
    if (!streamMissing) throw error;
  }
  try {
    return await viaPost(req, opts);
  } catch (error) {
    if (isUnreachable(error)) return { result: getSample(req.mode), source: "sample" };
    throw error;
  }
}

export async function checkHealth(fetchImpl: typeof fetch = fetch, baseUrl = API_URL): Promise<HealthResponse | null> {
  try {
    const res = await fetchImpl(`${baseUrl}/health`, { signal: AbortSignal.timeout(2500) });
    if (!res.ok) return null;
    return (await res.json()) as HealthResponse;
  } catch {
    return null;
  }
}

export type AlertOutcome =
  | { kind: "watching"; response: AlertResponse }
  | { kind: "offline" }
  | { kind: "error"; message: string };

export async function createAlert(req: AlertRequest, fetchImpl: typeof fetch = fetch, baseUrl = API_URL): Promise<AlertOutcome> {
  try {
    const res = await send(fetchImpl, `${baseUrl}/v1/alerts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
    });
    if (!res.ok) return { kind: "error", message: (await toApiError(res)).message };
    const body = (await res.json()) as AlertResponse;
    if (body.status !== "watching") return { kind: "error", message: "The API did not confirm the alert." };
    return { kind: "watching", response: body };
  } catch (error) {
    if (isUnreachable(error)) return { kind: "offline" };
    return { kind: "error", message: "The alert could not be saved." };
  }
}
