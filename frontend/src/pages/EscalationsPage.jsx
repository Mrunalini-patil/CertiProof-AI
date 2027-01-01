import React, { useEffect, useState } from 'react';
import { Building2, ShieldCheck } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { PageHeader, StatusBadge } from '../components/UI';

export default function EscalationsPage() {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [responseNote, setResponseNote] = useState('');
  const [msg, setMsg] = useState('');

  const load = () => api('/api/escalations').then(setItems).catch(() => {});
  useEffect(() => { load(); }, []);

  const consent = async (id, consented) => {
    try {
      await api(`/api/escalations/${id}/consent`, { method: 'POST', body: { consented, note: consented ? 'Candidate authorized issuer verification request.' : 'Candidate declined escalation.' } });
      setMsg(consented ? 'Consent granted! Reviewer may now log the issuer verification request.' : 'Consent withdrawn.');
      await load();
    } catch (e) { setMsg(e.message); }
  };

  const recordResponse = async (id, status) => {
    try {
      await api(`/api/escalations/${id}/record-response`, {
        method: 'POST',
        body: {
          status,
          issuer_response: responseNote || `Demo workflow recorded issuer response: ${status}.`,
          share_with_recruiters: status === 'confirmed',
        },
      });
      setMsg(`Issuer response recorded as '${status}' (demo audit workflow — no live external issuer contacted).`);
      setResponseNote('');
      await load();
    } catch (e) { setMsg(e.message); }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Certificate Issuer Escalation"
        subtitle="Uncertain certificates are escalated ONLY after explicit candidate permission. We never pretend an external issuer confirmed a credential unless received."
      />

      {msg && <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-sm text-blue-800">{msg}</div>}

      <div className="space-y-4">
        {items.map((e) => (
          <div key={e.id} className="card-surface p-6 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center">
                  <Building2 className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="font-bold text-slate-900">{e.issuer_name} — {e.certificate?.course_title || 'Certificate'}</h2>
                  <p className="text-xs text-slate-500">Candidate: {e.candidate_name} • Cert ID: {e.certificate?.certificate_id_code || 'Missing'}</p>
                </div>
              </div>
              <StatusBadge status={e.status} size="lg" />
            </div>

            <p className="text-sm text-slate-700">{e.request_note}</p>
            {e.issuer_response && (
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700">
                <b>Recorded Response:</b> {e.issuer_response}
              </div>
            )}

            <div className="flex items-center gap-2 text-xs">
              <ShieldCheck className={`w-4 h-4 ${e.candidate_consented ? 'text-emerald-600' : 'text-amber-600'}`} />
              <span>
                Candidate Consent: <b>{e.candidate_consented ? 'AUTHORIZED' : 'NOT YET GRANTED'}</b>
              </span>
            </div>

            {user?.role === 'candidate' && (
              <div className="flex flex-wrap gap-2.5">
                <button onClick={() => consent(e.id, true)} className="btn-primary text-xs">
                  Authorize Issuer Escalation
                </button>
                {e.candidate_consented && (
                  <button onClick={() => consent(e.id, false)} className="btn-secondary text-xs">
                    Withdraw Consent
                  </button>
                )}
              </div>
            )}

            {(user?.role === 'reviewer' || user?.role === 'admin') && (
              <div className="pt-3 border-t border-slate-200 space-y-2.5">
                <input
                  className="input-field text-xs"
                  placeholder="Optional issuer response note (demo audit log)..."
                  value={responseNote}
                  onChange={(ev) => setResponseNote(ev.target.value)}
                />
                <div className="flex flex-wrap gap-2">
                  <button disabled={!e.candidate_consented} onClick={() => recordResponse(e.id, 'confirmed')} className="px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold disabled:opacity-40 cursor-pointer">
                    Record Confirmed
                  </button>
                  <button disabled={!e.candidate_consented} onClick={() => recordResponse(e.id, 'unanswered')} className="px-3.5 py-1.5 rounded-lg bg-amber-500 text-white text-xs font-semibold disabled:opacity-40 cursor-pointer">
                    Record Unanswered
                  </button>
                  <button disabled={!e.candidate_consented} onClick={() => recordResponse(e.id, 'rejected')} className="px-3.5 py-1.5 rounded-lg bg-red-600 text-white text-xs font-semibold disabled:opacity-40 cursor-pointer">
                    Record Rejected
                  </button>
                </div>
                {!e.candidate_consented && <p className="text-[11px] text-amber-700">Waiting for candidate consent before issuer escalation can be recorded.</p>}
              </div>
            )}
          </div>
        ))}
        {items.length === 0 && <div className="card-surface p-8 text-center text-sm text-slate-500">No certificate escalations currently queued.</div>}
      </div>
    </div>
  );
}
