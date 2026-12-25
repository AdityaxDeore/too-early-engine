"use client";

import { useId, useState, type FormEvent } from "react";
import { createAlert } from "@/lib/api";
import type { WakeCondition } from "@/lib/types";
import styles from "./AlertForm.module.css";

type FormState =
  | { kind: "idle" }
  | { kind: "sending" }
  | { kind: "watching"; id: string }
  | { kind: "offline" }
  | { kind: "error"; message: string };

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Posts to /v1/alerts. Confirms only what the API confirmed; offline says nothing was saved. */
export function AlertForm({ idea, conditions }: { idea: string; conditions: readonly WakeCondition[] }) {
  const id = useId();
  const watchable = conditions.filter((c) => c.status !== "met");
  const [email, setEmail] = useState("");
  const [condition, setCondition] = useState(watchable[0]?.metric ?? conditions[0]?.metric ?? "");
  const [state, setState] = useState<FormState>({ kind: "idle" });
  const [invalid, setInvalid] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!EMAIL.test(email.trim())) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    setState({ kind: "sending" });
    const out = await createAlert({ email: email.trim(), idea, wake_condition: condition });
    if (out.kind === "watching") setState({ kind: "watching", id: out.response.id });
    else if (out.kind === "offline") setState({ kind: "offline" });
    else setState({ kind: "error", message: out.message });
  }

  const help =
    invalid
      ? "That address looks incomplete. Write it as name@example.com."
      : state.kind === "watching"
        ? `Watching. Alert ${state.id} is saved; the API sends nothing in demo mode.`
        : state.kind === "offline"
          ? "The API is not running, so nothing was saved. Start it and try again."
          : state.kind === "error"
            ? state.message
            : "One email when the condition is met. Nothing else.";
  const tone = invalid || state.kind === "error" || state.kind === "offline" ? "error" : undefined;

  if (!conditions.length) return null;
  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <h3 className={styles.title}>Tell me when it wakes</h3>
      <div className={styles.fields}>
        <div>
          <label className="label" htmlFor={`${id}-cond`}>
            Condition to watch
          </label>
          <select id={`${id}-cond`} className={`field ${styles.select}`} value={condition} onChange={(e) => setCondition(e.target.value)}>
            {conditions.map((c) => (
              <option key={c.metric} value={c.metric}>
                {c.metric}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor={`${id}-email`}>
            Email address
          </label>
          <input
            id={`${id}-email`}
            className="field"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={invalid || undefined}
            aria-describedby={`${id}-help`}
            required
          />
        </div>
        <button className="btn" type="submit" disabled={state.kind === "sending"} aria-busy={state.kind === "sending" || undefined}>
          {state.kind === "sending" ? "Saving" : "Watch this condition"}
        </button>
        <p id={`${id}-help`} className="help" data-tone={tone} aria-live="polite">
          {help}
        </p>
      </div>
    </form>
  );
}
