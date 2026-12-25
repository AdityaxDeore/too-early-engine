import styles from "./Nav.module.css";

export type ApiHealth = { kind: "checking" } | { kind: "up"; demo: boolean } | { kind: "down" };

const HEALTH_COPY: Record<ApiHealth["kind"] | "demo", string> = {
  checking: "Checking the API",
  up: "Live API connected",
  demo: "API in demo mode, seed data only",
  down: "API offline, answers will use sample data",
};

export function Nav({ health }: { health: ApiHealth }) {
  const key = health.kind === "up" && health.demo ? "demo" : health.kind;
  return (
    <header className={styles.nav}>
      <div className={`container ${styles.row}`}>
        <a className="wordmark" href="/">
          Too Early
        </a>
        <p className={styles.health} role="status" data-state={key}>
          {HEALTH_COPY[key]}
        </p>
      </div>
    </header>
  );
}
