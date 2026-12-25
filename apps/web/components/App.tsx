"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, analyze, checkHealth, isAbort, type AnalyzeOutcome } from "@/lib/api";
import { DEFAULT_BUDGET_USD } from "@/lib/config";
import type { AnalyzeRequest, TraceStep } from "@/lib/types";
import { Footer } from "./Footer";
import { Hero } from "./hero/Hero";
import { Nav, type ApiHealth } from "./Nav";
import { Results } from "./results/Results";
import { RunError } from "./results/RunError";
import { Trace } from "./results/Trace";
import styles from "./App.module.css";

type RunState =
  | { phase: "idle" }
  | { phase: "running"; request: AnalyzeRequest; steps: TraceStep[] }
  | { phase: "done"; request: AnalyzeRequest; outcome: AnalyzeOutcome }
  | { phase: "error"; request: AnalyzeRequest; message: string };

function readIdeaFromUrl(): string {
  return new URLSearchParams(window.location.search).get("idea")?.slice(0, 500) ?? "";
}

export function App() {
  const [idea, setIdea] = useState("");
  const [health, setHealth] = useState<ApiHealth>({ kind: "checking" });
  const [run, setRun] = useState<RunState>({ phase: "idle" });
  const abortRef = useRef<AbortController | null>(null);
  const regionRef = useRef<HTMLDivElement>(null);

  const submit = useCallback(async (request: AnalyzeRequest) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setRun({ phase: "running", request, steps: [] });
    const url = new URL(window.location.href);
    if (request.idea) url.searchParams.set("idea", request.idea);
    else url.searchParams.delete("idea");
    window.history.replaceState(null, "", url);
    try {
      const outcome = await analyze(request, {
        signal: controller.signal,
        onStep: (step) => setRun((r) => (r.phase === "running" ? { ...r, steps: [...r.steps, step] } : r)),
      });
      setRun({ phase: "done", request, outcome });
      if (outcome.source === "sample") setHealth({ kind: "down" });
    } catch (error) {
      if (isAbort(error)) return;
      const message = error instanceof ApiError ? error.message : "Something broke while reading the answer.";
      setRun({ phase: "error", request, message });
    }
  }, []);

  // A shared link (?idea=...) opens straight on its answer.
  useEffect(() => {
    const fromUrl = readIdeaFromUrl();
    setIdea(fromUrl);
    if (fromUrl.trim().length >= 3) submit({ idea: fromUrl.trim(), mode: "verdict", budget_usd: DEFAULT_BUDGET_USD });
    let alive = true;
    checkHealth().then((h) => {
      if (alive) setHealth(h ? { kind: "up", demo: h.demo } : { kind: "down" });
    });
    return () => {
      alive = false;
      abortRef.current?.abort();
    };
  }, [submit]);

  const phase = run.phase;
  useEffect(() => {
    if (phase === "idle") return;
    const el = regionRef.current;
    if (!el) return;
    el.scrollIntoView({ block: "start" });
    if (phase === "done" || phase === "error") el.focus({ preventScroll: true });
  }, [phase]);

  return (
    <>
      <a className="skip" href="#results">
        Skip to the answer
      </a>
      <Nav health={health} />
      <main>
        <Hero idea={idea} onIdeaChange={setIdea} onSubmit={submit} running={run.phase === "running"} />
        <div id="results" ref={regionRef} tabIndex={-1} className={styles.region} aria-busy={run.phase === "running"}>
          {run.phase === "running" && (
            <div className={`container ${styles.pending}`}>
              <h2 className={styles.pendingTitle}>Reading the record</h2>
              <Trace steps={run.steps} mode={run.request.mode} running />
            </div>
          )}
          {run.phase === "done" && <Results outcome={run.outcome} askedIdea={run.request.idea} />}
          {run.phase === "error" && <RunError message={run.message} onRetry={() => submit(run.request)} />}
        </div>
      </main>
      <Footer />
    </>
  );
}
