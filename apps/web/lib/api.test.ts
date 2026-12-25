import { describe, expect, it } from "vitest";
import { ApiError, analyze, createAlert, isAnalysisResult } from "./api";
import { getSample } from "./sample";
import type { AnalyzeRequest, TraceStep } from "./types";

const REQ: AnalyzeRequest = { idea: "smart glasses for navigation", mode: "verdict", budget_usd: 0.5 };
const LIVE = { ...getSample("verdict"), run_id: "live-1", demo: false };

const unreachable: typeof fetch = async () => {
  throw new TypeError("fetch failed");
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

function sse(events: { event: string; data: unknown }[]): Response {
  const text = events.map((e) => `event: ${e.event}\ndata: ${JSON.stringify(e.data)}\n\n`).join("");
  return new Response(text, { status: 200, headers: { "content-type": "text/event-stream" } });
}

describe("analyze", () => {
  it("returns labelled sample data only when the API is unreachable", async () => {
    const out = await analyze(REQ, { fetchImpl: unreachable, baseUrl: "http://x" });
    expect(out.source).toBe("sample");
    expect(out.result.demo).toBe(true);
  });

  it("streams steps and returns the live result", async () => {
    const step: TraceStep = { step: "historian", status: "ok", detail: "d", tokens: 10, cost_usd: 0.001, latency_ms: 5 };
    const seen: TraceStep[] = [];
    const fetchImpl: typeof fetch = async () => sse([{ event: "step", data: step }, { event: "result", data: LIVE }]);
    const out = await analyze(REQ, { fetchImpl, baseUrl: "http://x", onStep: (s) => seen.push(s) });
    expect(seen).toEqual([step]);
    expect(out).toEqual({ result: LIVE, source: "live" });
  });

  it("falls back to the plain POST when the stream route is missing", async () => {
    const calls: string[] = [];
    const fetchImpl: typeof fetch = async (input) => {
      const url = String(input);
      calls.push(url);
      return url.endsWith("/stream") ? new Response("", { status: 404 }) : json({ ...LIVE, demo: true });
    };
    const out = await analyze(REQ, { fetchImpl, baseUrl: "http://x" });
    expect(calls).toEqual(["http://x/v1/analyze/stream", "http://x/v1/analyze"]);
    expect(out.source).toBe("demo");
  });

  it("calls fetch unbound, as browsers require", async () => {
    const strictFetch = function (this: unknown) {
      if (this !== undefined && this !== globalThis) throw new TypeError("Illegal invocation");
      return Promise.resolve(sse([{ event: "result", data: LIVE }]));
    } as unknown as typeof fetch;
    const out = await analyze(REQ, { fetchImpl: strictFetch, baseUrl: "http://x" });
    expect(out.source).toBe("live");
  });

  it("surfaces client-side failures instead of showing sample data", async () => {
    const step: TraceStep = { step: "historian", status: "ok", detail: "d", tokens: 1, cost_usd: 0, latency_ms: 1 };
    const fetchImpl: typeof fetch = async () => sse([{ event: "step", data: step }]);
    const onStep = () => {
      throw new TypeError("render bug");
    };
    await expect(analyze(REQ, { fetchImpl, baseUrl: "http://x", onStep })).rejects.toThrow("render bug");
  });

  it("throws API errors instead of hiding them behind sample data", async () => {
    const fetchImpl: typeof fetch = async () => json({ error: { code: "budget_exceeded", message: "Over budget." } }, 402);
    await expect(analyze(REQ, { fetchImpl, baseUrl: "http://x" })).rejects.toEqual(new ApiError("budget_exceeded", "Over budget.", 402));
  });

  it("rejects a response in the wrong shape", async () => {
    const fetchImpl: typeof fetch = async (input) => (String(input).endsWith("/stream") ? new Response("", { status: 405 }) : json({ ok: true }));
    await expect(analyze(REQ, { fetchImpl, baseUrl: "http://x" })).rejects.toMatchObject({ code: "bad_shape" });
  });
});

describe("isAnalysisResult", () => {
  it("accepts the sample and rejects partial objects", () => {
    expect(isAnalysisResult(getSample("founder"))).toBe(true);
    expect(isAnalysisResult({ run_id: "x" })).toBe(false);
    expect(isAnalysisResult(null)).toBe(false);
  });
});

describe("createAlert", () => {
  const req = { email: "a@b.co", idea: "x", wake_condition: "y" };
  it("reports offline when the API is down", async () => {
    expect(await createAlert(req, unreachable, "http://x")).toEqual({ kind: "offline" });
  });
  it("confirms only a watching response", async () => {
    expect(await createAlert(req, async () => json({ id: "a1", status: "watching" }), "http://x")).toEqual({
      kind: "watching",
      response: { id: "a1", status: "watching" },
    });
    expect((await createAlert(req, async () => json({ id: "a1", status: "other" }), "http://x")).kind).toBe("error");
  });
  it("passes the API's error message through", async () => {
    const out = await createAlert(req, async () => json({ error: { code: "invalid_input", message: "Bad email." } }, 422), "http://x");
    expect(out).toEqual({ kind: "error", message: "Bad email." });
  });
});
