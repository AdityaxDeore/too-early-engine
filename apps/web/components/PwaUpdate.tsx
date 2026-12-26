"use client";

import { useEffect, useState } from "react";
import { registerServiceWorker } from "@/lib/pwa";
import styles from "./PwaUpdate.module.css";

/** Registers the service worker (production only) and offers a reload when an update is ready. */
export function PwaUpdate() {
  const [apply, setApply] = useState<(() => void) | null>(null);

  useEffect(() => {
    if (process.env.NODE_ENV !== "production") return;
    return registerServiceWorker((fn) => setApply(() => fn));
  }, []);

  if (!apply) return null;
  return (
    <div className={styles.bar} role="status">
      <span>A new version of Too Early is ready.</span>
      <button type="button" className={styles.button} onClick={apply}>
        Reload
      </button>
    </div>
  );
}
