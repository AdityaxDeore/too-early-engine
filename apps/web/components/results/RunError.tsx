import styles from "./RunError.module.css";

/** The API answered with an error. Shown as is: sample data never stands in for a real error. */
export function RunError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className={`container ${styles.error}`} role="alert">
      <h2 className={styles.title}>The run stopped</h2>
      <p className={styles.message}>{message}</p>
      <button type="button" className="btn" onClick={onRetry}>
        Try again
      </button>
    </div>
  );
}
