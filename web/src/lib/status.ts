// Shared risk-badge logic between the landing page (cheap flags) and the
// detail page (richer flags) -- same 0/1/2+ banding either way, so a badge
// means the same thing wherever it appears.
export type RiskLevel = "good" | "attention" | "risk";

export function riskLevel(flags: boolean[]): RiskLevel {
  const count = flags.filter(Boolean).length;
  if (count === 0) return "good";
  if (count === 1) return "attention";
  return "risk";
}

export const RISK_LABEL: Record<RiskLevel, string> = {
  good: "Good standing",
  attention: "Needs attention",
  risk: "At risk",
};
