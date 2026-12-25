"use client";

import { useId, useState, type FormEvent } from "react";
import { BUDGET_OPTIONS, DEFAULT_BUDGET_USD } from "@/lib/config";
import type { AnalyzeRequest, FounderProfile } from "@/lib/types";
import { FounderFields, EMPTY_PROFILE, toProfile, type ProfileDraft } from "./FounderFields";
import styles from "./IdeaForm.module.css";

const EXAMPLES = ["smart glasses for navigation", "30-minute grocery delivery", "a voice assistant for the home", "an AI pin you wear"];
const MAX_IDEA = 500;

interface Props {
  idea: string;
  onIdeaChange: (idea: string) => void;
  onSubmit: (req: AnalyzeRequest) => void;
  running: boolean;
}

export function IdeaForm({ idea, onIdeaChange, onSubmit, running }: Props) {
  const ids = useId();
  const [founder, setFounder] = useState(false);
  const [draft, setDraft] = useState<ProfileDraft>(EMPTY_PROFILE);
  const [budget, setBudget] = useState(DEFAULT_BUDGET_USD);
  const [error, setError] = useState("");

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const text = idea.trim();
    if (!founder && text.length < 3) {
      setError("Write the idea in a few words, for example: smart glasses for navigation.");
      return;
    }
    if (text.length > MAX_IDEA) {
      setError(`Keep it under ${MAX_IDEA} characters.`);
      return;
    }
    setError("");
    const profile: FounderProfile | undefined = founder ? toProfile(draft) : undefined;
    onSubmit({ idea: text, mode: founder ? "founder" : "verdict", budget_usd: budget, ...(profile ? { founder_profile: profile } : {}) });
  }

  const helpId = `${ids}-help`;
  return (
    <form className={styles.form} onSubmit={submit} noValidate aria-busy={running}>
      <label className="visually-hidden" htmlFor={`${ids}-idea`}>
        Your idea
      </label>
      <div className={styles.row}>
        <input
          id={`${ids}-idea`}
          className={`field ${styles.idea}`}
          name="idea"
          value={idea}
          onChange={(e) => onIdeaChange(e.target.value)}
          placeholder={founder ? "Optional: an idea, or leave blank to be matched" : "Describe the idea in a few words"}
          autoComplete="off"
          maxLength={MAX_IDEA + 20}
          aria-invalid={error ? true : undefined}
          aria-describedby={helpId}
        />
        <button className="btn" type="submit" disabled={running} aria-busy={running || undefined}>
          {running ? "Reading the record" : "Check the record"}
        </button>
      </div>
      <p id={helpId} className="help" data-tone={error ? "error" : undefined} aria-live="polite">
        {error}
      </p>

      <div className={styles.controls}>
        <div className={styles.examples} role="group" aria-label="Example ideas">
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className={styles.example} onClick={() => onIdeaChange(ex)} aria-pressed={idea === ex}>
              {ex}
            </button>
          ))}
        </div>
        <div className={styles.settings}>
          <button
            type="button"
            role="switch"
            aria-checked={founder}
            className={styles.switch}
            onClick={() => setFounder((f) => !f)}
            aria-controls={`${ids}-founder`}
          >
            <span className={styles.track} aria-hidden="true">
              <span className={styles.thumb} />
            </span>
            Founder mode
          </button>
          <label className={styles.budget}>
            <span>Spend cap</span>
            <select className={styles.select} value={budget} onChange={(e) => setBudget(Number(e.target.value))}>
              {BUDGET_OPTIONS.map((b) => (
                <option key={b} value={b}>
                  {`$${b.toFixed(2)}`}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div id={`${ids}-founder`} hidden={!founder}>
        <FounderFields draft={draft} onChange={setDraft} />
      </div>
    </form>
  );
}
