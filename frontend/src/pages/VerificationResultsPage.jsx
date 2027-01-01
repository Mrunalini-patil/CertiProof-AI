import React, { useEffect, useState } from 'react';
import { CheckSquare } from 'lucide-react';
import { api } from '../lib/api';
import { PageHeader, StatusBadge } from '../components/UI';

export default function VerificationResultsPage() {
  const [decisions, setDecisions] = useState([]);

  useEffect(() => {
    api('/api/verification/decisions').then(setDecisions).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Verification Decisions & Audit History"
        subtitle="Central decision engine outputs combining Extraction, Validation, and Fraud Detection agents with full explanations and timestamps."
      />
      <div className="space-y-4">
        {decisions.map((d) => (
          <div key={d.id} className="card-surface p-5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <CheckSquare className="w-4 h-4 text-blue-600" />
                <span className="font-mono text-xs text-slate-600">{(d.evidence_refs || []).join(', ')}</span>
                <span className="text-xs text-slate-400">• {d.decided_by}</span>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-xs font-semibold text-slate-700">Confidence: {d.confidence_score}%</span>
                <StatusBadge status={d.status} />
              </div>
            </div>
            <p className="text-sm text-slate-700">{d.explanation}</p>
            <p className="text-[11px] text-slate-400">Decided at: {new Date(d.created_at).toLocaleString()}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
