import { AlertTriangle, CheckCircle2, EyeOff, HelpCircle, ShieldAlert, XCircle } from 'lucide-react';
import type { OverallDecision, PresenceStatus } from '../types/inspection';

export function PresenceBadge({ status, anomalies = [] }: { status: PresenceStatus; anomalies?: string[] }) {
  const hasAnomaly = status === 'PRESENT' && anomalies.length > 0;

  if (status === 'PRESENT' && !hasAnomaly) {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[#15803D]/30 bg-[#ECFDF3] px-2 py-0.5 text-xs font-medium text-[#146C34]">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        PRESENT
      </span>
    );
  }
  if (status === 'PRESENT' && hasAnomaly) {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[#B7791F]/35 bg-[#FEF7EA] px-2 py-0.5 text-xs font-medium text-[#85520E]">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        PRESENT (ANOMALY)
      </span>
    );
  }
  if (status === 'ABSENT') {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[#DC2626]/30 bg-[#FEF2F2] px-2 py-0.5 text-xs font-medium text-[#B91C1C]">
        <XCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        ABSENT
      </span>
    );
  }
  if (status === 'UNCERTAIN') {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[#B7791F]/35 bg-[#FEF7EA] px-2 py-0.5 text-xs font-medium text-[#85520E]">
        <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        UNCERTAIN
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-[#F4F6F8] px-2 py-0.5 text-xs font-medium text-[#475569]">
      <EyeOff className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      NOT VISIBLE
    </span>
  );
}

export function DecisionBadge({ decision }: { decision: OverallDecision | null | undefined }) {
  if (decision === 'PASS') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-[#15803D]/30 bg-[#ECFDF3] px-2.5 py-1 text-xs font-semibold tracking-wide text-[#146C34]">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        PASS
      </span>
    );
  }
  if (decision === 'FAIL') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-[#DC2626]/30 bg-[#FEF2F2] px-2.5 py-1 text-xs font-semibold tracking-wide text-[#B91C1C]">
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
        FAIL
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded border border-[#B7791F]/35 bg-[#FEF7EA] px-2.5 py-1 text-xs font-semibold tracking-wide text-[#85520E]">
      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
      {decision || 'REVIEW'}
    </span>
  );
}
