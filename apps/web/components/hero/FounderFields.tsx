"use client";

import { useId } from "react";
import type { Budget, FounderProfile, TimeCommitment } from "@/lib/types";
import styles from "./FounderFields.module.css";

export interface ProfileDraft {
  skills: string;
  interests: string;
  budget: Budget;
  time: TimeCommitment;
  location: string;
}

export const EMPTY_PROFILE: ProfileDraft = { skills: "", interests: "", budget: "low", time: "weeks", location: "" };

const list = (text: string) =>
  text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 12);

export function toProfile(d: ProfileDraft): FounderProfile {
  return { skills: list(d.skills), interests: list(d.interests), budget: d.budget, time: d.time, location: d.location.trim() };
}

interface ChoiceProps<T extends string> {
  legend: string;
  name: string;
  value: T;
  options: readonly { value: T; label: string }[];
  onChange: (v: T) => void;
}

function Choice<T extends string>({ legend, name, value, options, onChange }: ChoiceProps<T>) {
  return (
    <fieldset className={styles.choice}>
      <legend className="label">{legend}</legend>
      <div className={styles.segments}>
        {options.map((o) => (
          <label key={o.value} className={styles.segment}>
            <input type="radio" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} />
            <span>{o.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** The five questions Founder Mode asks before matching or briefing. */
export function FounderFields({ draft, onChange }: { draft: ProfileDraft; onChange: (d: ProfileDraft) => void }) {
  const id = useId();
  const set = <K extends keyof ProfileDraft>(key: K, value: ProfileDraft[K]) => onChange({ ...draft, [key]: value });
  return (
    <fieldset className={styles.profile}>
      <legend className={styles.legend}>Five questions so the brief fits you</legend>
      <div className={styles.grid}>
        <div>
          <label className="label" htmlFor={`${id}-skills`}>
            1. Skills you bring, comma separated
          </label>
          <input
            id={`${id}-skills`}
            className="field"
            value={draft.skills}
            onChange={(e) => set("skills", e.target.value)}
            placeholder="hardware, sales, python"
          />
        </div>
        <div>
          <label className="label" htmlFor={`${id}-interests`}>
            2. Spaces you care about
          </label>
          <input
            id={`${id}-interests`}
            className="field"
            value={draft.interests}
            onChange={(e) => set("interests", e.target.value)}
            placeholder="mobility, health"
          />
        </div>
        <Choice
          legend="3. Money you can put in"
          name={`${id}-budget`}
          value={draft.budget}
          onChange={(v) => set("budget", v)}
          options={[
            { value: "low", label: "Low" },
            { value: "medium", label: "Medium" },
            { value: "high", label: "High" },
          ]}
        />
        <Choice
          legend="4. Time before you need a signal"
          name={`${id}-time`}
          value={draft.time}
          onChange={(v) => set("time", v)}
          options={[
            { value: "weeks", label: "Weeks" },
            { value: "months", label: "Months" },
          ]}
        />
        <div>
          <label className="label" htmlFor={`${id}-location`}>
            5. Where you are
          </label>
          <input
            id={`${id}-location`}
            className="field"
            value={draft.location}
            onChange={(e) => set("location", e.target.value)}
            placeholder="City"
            autoComplete="address-level2"
          />
        </div>
      </div>
    </fieldset>
  );
}
