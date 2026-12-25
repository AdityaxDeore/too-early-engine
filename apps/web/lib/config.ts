const DEFAULT_API_URL = "http://localhost:8000";

/** Base URL of the Too Early API, without a trailing slash. */
export const API_URL: string = (process.env.NEXT_PUBLIC_API_URL || DEFAULT_API_URL).replace(/\/+$/, "");

/** Spend caps offered in the form, in USD. The API enforces the cap. */
export const BUDGET_OPTIONS: readonly number[] = [0.1, 0.5, 1];
export const DEFAULT_BUDGET_USD = 0.5;

/** The sample-data label, word for word as the product brief specifies it. */
export const SAMPLE_LABEL = "sample data \u2014 start the API for live analysis";
