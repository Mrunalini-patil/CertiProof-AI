import React, { useEffect, useState } from 'react';
import { FolderSearch, ShieldAlert, CheckCircle2, ClipboardCheck } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';

export default function EvidenceExplorerPage() {
  const { user } = useAuth();
  const [records, setRecords] = useState([]);
  const [filter, setFilter] = useState('ALL');
  const [selected, setSelected] = useState(null);
  const [msg, setMsg] = useState('');

  const load = async () => {
    const data = await api('/api/evidence');
    setRecords(data);
    if (!selected && data.length > 0) setSelected(data[0]);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const filtered = records.filter((r) => filter === 'ALL' || r.status === filter);

  const requestReview = async (id) => {
    try {
      await api(`/api/evidence/${id}/request-review`, { method: 'POST' });
      setMsg('Human review requested and routed to the Reviewer Portal.');
      await load();
    } catch (e) {
      setMsg(e.message);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Evidence Explorer"
        subtitle="Inspect every session collected, its source provenance, structured extraction, validation checks, and fraud detection signals."
        badge={<DemoBadge />}
      />

      {msg && <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-sm text-blue-800">{msg}</div>}

      <div className="flex flex-wrap gap-2">
        {['ALL', 'VERIFIED', 'NEEDS_HUMAN_REVIEW', 'FLAGGED', 'REJECTED'].map((st) => (
          <button
            key={st}
            onClick={() => setFilter(st)}
            className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border cursor-pointer ${
              filter === st ? 'bg-[#0A1628] text-white border-[#0A1628]' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
          >
            {st.replaceAll('_', ' ')}
          </button>
        ))}
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-3">
          {filtered.map((rec) => (
            <button
              key={rec.id}
              onClick={() => setSelected(rec)}
              className={`w-full text-left card-surface p-4 cursor-pointer transition-colors ${
                selected?.id === rec.id ? 'border-[#2563EB] ring-2 ring-blue-100' : 'hover:border-slate-300'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="font-semibold text-sm text-slate-900">{rec.title}</p>
                <StatusBadge status={rec.status} />
              </div>
              <p className="text-xs font-mono text-slate-500 mt-1">{rec.session_id} • {rec.source}</p>
              <div className="flex items-center justify-between text-xs text-slate-600 mt-2">
                <span>{Math.round(rec.duration_minutes)} min</span>
                <span>Conf: <b>{rec.confidence_score}%</b> • Risk: <b>{rec.fraud_result?.risk_score ?? 0}</b></span>
              </div>
            </button>
          ))}
          {filtered.length === 0 && (
            <div className="card-surface p-8 text-center text-sm text-slate-500">
              <FolderSearch className="w-6 h-6 mx-auto mb-2 text-slate-400" />
              No evidence records match this filter.
            </div>
          )}
        </div>

        <div className="lg:col-span-7">
          {selected ? (
            <div className="card-surface p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-slate-200">
                <div>
                  <h2 className="text-lg font-bold text-[#0A1628]">{selected.title}</h2>
                  <p className="text-xs text-slate-500 mt-1">{selected.source_provenance}</p>
                </div>
                <StatusBadge status={selected.status} size="lg" />
              </div>

              <p className="text-sm text-slate-700">{selected.summary}</p>

              <div className="grid sm:grid-cols-2 gap-4">
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
                  <h3 className="text-xs font-bold uppercase text-slate-700 mb-2 flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-blue-600" /> Agent 2: Validation ({selected.validation_result?.validation_score}/100)
                  </h3>
                  <p className="text-xs font-medium text-slate-600 mb-2">
                    Type: {selected.validation_result?.evidence_classification}
                  </p>
                  {(selected.validation_result?.checks_passed || []).map((c, i) => (
                    <p key={i} className="text-xs text-emerald-700">✓ {c}</p>
                  ))}
                  {(selected.validation_result?.issues || []).map((c, i) => (
                    <p key={i} className="text-xs text-amber-800 mt-1">! {c}</p>
                  ))}
                </div>

                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
                  <h3 className="text-xs font-bold uppercase text-slate-700 mb-2 flex items-center gap-1.5">
                    <ShieldAlert className="w-4 h-4 text-red-600" /> Agent 3: Fraud Risk ({selected.fraud_result?.risk_score}/100)
                  </h3>
                  <p className="text-xs text-slate-700 mb-2">{selected.fraud_result?.primary_reason}</p>
                  {(selected.fraud_result?.findings || []).map((f, i) => (
                    <div key={i} className="mt-1.5 p-2 rounded bg-red-50 border border-red-200 text-xs text-red-800">
                      <b>{f.code}</b>: {f.reason}
                    </div>
                  ))}
                  <p className="text-[11px] text-slate-500 mt-2 italic">{selected.fraud_result?.authorship_disclaimer}</p>
                </div>
              </div>

              {user?.role === 'candidate' && selected.status !== 'VERIFIED' && (
                <button onClick={() => requestReview(selected.id)} className="btn-secondary">
                  <ClipboardCheck className="w-4 h-4" /> Request Human Review
                </button>
              )}

              <div>
                <h3 className="text-xs font-bold uppercase text-slate-500 mb-2">Raw Session Metadata</h3>
                <pre className="p-3 rounded-xl bg-[#0A1628] text-blue-100 text-[11px] overflow-x-auto max-h-56">
                  {JSON.stringify(selected.raw_payload, null, 2)}
                </pre>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
