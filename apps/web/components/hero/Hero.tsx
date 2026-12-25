"use client";

import type { AnalyzeRequest } from "@/lib/types";
import { IdeaForm } from "./IdeaForm";
import { SeedRecord } from "./SeedRecord";
import styles from "./Hero.module.css";

interface Props {
  idea: string;
  onIdeaChange: (idea: string) => void;
  onSubmit: (req: AnalyzeRequest) => void;
  running: boolean;
}

export function Hero({ idea, onIdeaChange, onSubmit, running }: Props) {
  return (
    <section className={styles.hero} aria-labelledby="hero-title">
      <div className={`container ${styles.inner}`}>
        <div className={styles.ask}>
          <h1 id="hero-title" className={styles.title}>
            Was your idea just too early?
          </h1>
          <p className={styles.lede}>See who tried it, what stopped them, and whether that changed.</p>
          <IdeaForm idea={idea} onIdeaChange={onIdeaChange} onSubmit={onSubmit} running={running} />
        </div>
        <SeedRecord query={idea} />
      </div>
    </section>
  );
}
