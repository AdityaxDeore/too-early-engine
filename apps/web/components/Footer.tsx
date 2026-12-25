import { API_URL } from "@/lib/config";
import styles from "./Footer.module.css";

export function Footer() {
  return (
    <footer className={styles.footer}>
      <div className={`container ${styles.inner}`}>
        <p className={`wordmark ${styles.mark}`}>Too Early</p>
        <p className={styles.rule}>
          Every attempt and blocker links to its source. A claim without one is dropped, and quotes appear only when they are verbatim.
        </p>
        <dl className={styles.meta}>
          <div>
            <dt>API</dt>
            <dd className="figure">{API_URL}</dd>
          </div>
          <div>
            <dt>Seed record</dt>
            <dd>Attempts sourced from linked Wikipedia articles</dd>
          </div>
        </dl>
      </div>
    </footer>
  );
}
