import { RISK_LABEL, type RiskLevel } from "@/lib/status";

const STYLES: Record<RiskLevel, string> = {
  good: "bg-green-100 text-green-800",
  attention: "bg-amber-100 text-amber-800",
  risk: "bg-red-100 text-red-800",
};

export function StatusBadge({ level }: { level: RiskLevel }) {
  return (
    <span className={`inline-block rounded-full px-3 py-1 text-xs font-semibold ${STYLES[level]}`}>
      {RISK_LABEL[level]}
    </span>
  );
}
