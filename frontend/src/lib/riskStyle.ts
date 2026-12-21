import type { RiskLevel } from "./situation";

/** Colours of the host–vector study's four warning levels. */
export const RISK_STYLE: Record<RiskLevel, { color: string; bg: string; border: string }> = {
  Low: { color: "var(--positive-solid)", bg: "var(--positive-soft-bg)", border: "var(--positive-border)" },
  Moderate: { color: "var(--warning-solid)", bg: "var(--warning-soft-bg)", border: "var(--warning-border)" },
  High: { color: "var(--warning-bright)", bg: "var(--warning-soft-bg)", border: "var(--warning-border)" },
  Critical: { color: "var(--critical-solid)", bg: "var(--critical-soft-bg)", border: "var(--critical-border)" },
};
