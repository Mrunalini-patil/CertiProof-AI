import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ClipboardCheck, CheckCircle2, XCircle, HelpCircle } from 'lucide-react';
import { api } from '../lib/api';
import { PageHeader, StatusBadge } from '../components/UI';
import { useAuth } from '../context/AuthContext';

export default function ReviewerPortalPage() {
  const { user } = useAuth();
  const [cases, setCases] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [selected, setSelected] = useState(null);
  const [comment, setComment] = useState('');
  const [adminRequestMessage, setAdminRequestMessage] = useState('');
  const [msg, setMsg] = useState('');
  const [statusDrafts, setStatusDrafts] = useState({});
  const [tamperDemo, setTamperDemo] = useState(null);
  const [tamperLoading, setTamperLoading] = useState(false);

  const load = async () => {
    const [data, overview] = await Promise.all([
      api('/api/reviews'),
      api('/api/reviewer/candidates'),
    ]);
    setCases(data);
    setCandidates(overview);
    if (data.length > 0) {
      const updated = selected ? data.find((c) => c.id === selected.id) : data[0];
      setSelected(updated || data[0]);
    }
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const decide = async (decision) => {
    if (!selected) return;
    try {
      await api(`/api/reviews/${selected.id}/decide`, {
        method: 'POST',
        body: { decision, comment: comment || `Reviewer recorded decision: ${decision}.` },
      });
      setMsg(`Case #${selected.id} marked ${decision.toUpperCase()} and persisted to database.`);
      setComment('');
      await load();
    } catch (e) {
      setMsg(e.message);
    }
  };

  const requestAdminVerification = async () => {
    if (!selected) return;
    try {
      await api(`/api/reviews/${selected.id}/request-admin-verification`, {
        method: 'POST',
        body: { message: adminRequestMessage },
      });
      setMsg(`Admin verification requested for ${selected.candidate_name}'s certificate.`);
      setAdminRequestMessage('');
      await load();
    } catch (e) {
      setMsg(e.message);
    }
  };

  const updateEvidenceStatus = async (record) => {
    const status = statusDrafts[record.id] || record.status;
    try {
      const result = await api(`/api/reviewer/evidence/${record.id}/status`, {
        method: 'PUT',
        body: {
          status,
          comment: comment || `Reviewer changed evidence status to ${status}.`,
        },
      });
      setMsg(
        result.proof_id
          ? `Evidence status updated. New signed card revision: ${result.proof_id}.`
          : `Evidence status updated to ${status}. No verified evidence remains, so no active card was issued.`,
      );
      setStatusDrafts((previous) => {
        const next = { ...previous };
        delete next[record.id];
        return next;
      });
      await load();
    } catch (e) {
      setMsg(e.message);
    }
  };

  const runTamperDemo = async () => {
    if (!selected) return;
    setTamperLoading(true);
    setTamperDemo(null);
    try {
      const result = await api(`/api/reviews/${selected.id}/tamper-demo`, { method: 'POST' });
      setTamperDemo(result);
    } catch (e) {
      setMsg(e.message);
    } finally {
      setTamperLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Human Review Dashboard"
        subtitle="Audit flagged sessions, inspect agent reasoning summaries, examine certificates, and persist final reviewer decisions."
      />

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">{msg}</div>}

      <section className="space-y-3">
        <div>
          <h2 className="text-lg font-bold text-[#0A1628]">Candidate Records & Card Status</h2>
          <p className="text-sm text-slate-600">
            Review evidence decisions for every candidate. A smart card is listed only if one has been issued.
          </p>
        </div>
        <div className="grid lg:grid-cols-2 gap-4">
          {candidates.map((candidate) => (
            <div key={candidate.id} className="card-surface p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-bold text-slate-900">{candidate.full_name}</h3>
                  <p className="text-xs text-slate-500">{candidate.email}</p>
                </div>
                <div className="flex flex-wrap gap-1.5 justify-end">
                  {Object.entries(candidate.evidence_status_counts).map(([status, count]) => (
                    <span key={status} className="inline-flex items-center gap-1 text-[11px] text-slate-600">
                      <StatusBadge status={status} /> ×{count}
                    </span>
                  ))}
                </div>
              </div>

              {candidate.evidence.length > 0 ? (
                <div className="space-y-2">
                  {candidate.evidence.map((record) => (
                    <div key={record.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2">
                      <div className="min-w-40">
                        <p className="text-sm font-medium text-slate-800">{record.title}</p>
                        <p className="text-[11px] text-slate-500">
                          Confidence: {record.confidence_score}% • Risk: {record.risk_score}/100
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <select
                          className="input-field py-1.5 text-xs"
                          aria-label={`Set status for ${record.title}`}
                          value={statusDrafts[record.id] || record.status}
                          onChange={(event) => setStatusDrafts((previous) => ({
                            ...previous,
                            [record.id]: event.target.value,
                          }))}
                        >
                          <option value="VERIFIED">Verified</option>
                          <option value="NEEDS_HUMAN_REVIEW">Needs human review</option>
                          <option value="FLAGGED">Flagged</option>
                          <option value="REJECTED">Rejected</option>
                        </select>
                        <button
                          onClick={() => updateEvidenceStatus(record)}
                          disabled={(statusDrafts[record.id] || record.status) === record.status}
                          className="btn-secondary text-xs py-1.5"
                        >
                          Save
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-slate-500">No evidence records.</p>
              )}

              <div className="border-t border-slate-200 pt-3">
                <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Smart Cards</h4>
                <p className="text-[11px] text-slate-500 mb-2">
                  Reviewer status changes issue a new signed card revision; the previous card is revoked.
                </p>
                {candidate.cards.length > 0 ? (
                  <div className="space-y-2">
                    {candidate.cards.map((card) => (
                      <div key={card.proof_id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                        <div>
                          <p className="font-medium text-slate-800">{card.title}</p>
                          <p className="font-mono text-[11px] text-slate-500">{card.proof_id}</p>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <StatusBadge status={card.card_status} />
                          <StatusBadge status={card.verification_status} />
                          <StatusBadge status={card.integrity_result} />
                          <Link to={`/verify/${card.proof_id}`} className="text-xs font-semibold text-blue-700 hover:underline">
                            Check card
                          </Link>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No smart card issued.</p>
                )}
              </div>
            </div>
          ))}
          {candidates.length === 0 && (
            <div className="card-surface p-6 text-sm text-slate-500">No candidate records found.</div>
          )}
        </div>
      </section>

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-3">
          {cases.map((c) => (
            <button
              key={c.id}
              onClick={() => setSelected(c)}
              className={`w-full text-left card-surface p-4 cursor-pointer ${
                selected?.id === c.id ? 'border-[#2563EB] ring-2 ring-blue-100' : 'hover:border-slate-300'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="font-bold text-sm text-slate-900">#{c.id} • {c.candidate_name}</p>
                <StatusBadge status={c.status} />
              </div>
              <p className="text-xs text-slate-600 mt-1 line-clamp-2">{c.reason}</p>
              <div className="flex items-center justify-between text-[11px] text-slate-500 mt-2">
                <span className="uppercase font-semibold">{c.case_type.replaceAll('_', ' ')}</span>
                <span>Risk: <b>{c.risk_score}/100</b> • Priority: <b className="uppercase">{c.priority}</b></span>
              </div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-7">
          {selected && (
            <div className="card-surface p-6 space-y-5">
              <div className="flex items-start justify-between gap-3 pb-4 border-b border-slate-200">
                <div>
                  <h2 className="text-lg font-bold text-[#0A1628] flex items-center gap-2">
                    <ClipboardCheck className="w-5 h-5 text-blue-600" />
                    Case #{selected.id} — {selected.candidate_name}
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">{selected.candidate_email}</p>
                </div>
                <StatusBadge status={selected.status} size="lg" />
              </div>

              <p className="text-sm text-slate-700">{selected.reason}</p>

              {selected.evidence && (
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-2 text-xs">
                  <p className="font-bold text-slate-900 text-sm">{selected.evidence.title}</p>
                  <p className="text-slate-600">{selected.evidence.summary}</p>
                  <p className="font-mono text-slate-500">
                    Duration: {selected.evidence.duration_minutes}m • Risk: {selected.evidence.fraud_result?.risk_score}/100 • Conf: {selected.evidence.confidence_score}%
                  </p>
                </div>
              )}

              {selected.certificate && (
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-1.5 text-xs">
                  <p className="font-bold text-slate-900 text-sm">Certificate: {selected.certificate.course_title}</p>
                  <p>Issuer: <b>{selected.certificate.issuer}</b> • ID: <b>{selected.certificate.certificate_id_code || 'Missing'}</b></p>
                  <p>Issue Date: <b>{selected.certificate.issue_date || 'MISSING'}</b> • Issuer Check: <b>{selected.certificate.issuer_verification_status}</b></p>
                  {selected.admin_verification_request && (
                    <div className="mt-2 border-t border-slate-200 pt-2">
                      <p>Admin request: <b className="uppercase">{selected.admin_verification_request.status.replaceAll('_', ' ')}</b></p>
                      <p>{selected.admin_verification_request.message}</p>
                      {selected.admin_verification_request.admin_comment && (
                        <p className="mt-1">Admin note: {selected.admin_verification_request.admin_comment}</p>
                      )}
                    </div>
                  )}
                </div>
              )}

              <div>
                <h3 className="text-xs font-bold uppercase text-slate-500 mb-2">Agent Findings</h3>
                <pre className="p-3 rounded-xl bg-[#0A1628] text-blue-100 text-[11px] overflow-x-auto max-h-48">
                  {JSON.stringify(selected.agent_findings, null, 2)}
                </pre>
              </div>

              {['suspicious', 'uncertain'].includes(selected.candidate_persona_tag) && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-amber-900">Synthetic tampered-record demo</h3>
                    <button
                      onClick={runTamperDemo}
                      disabled={tamperLoading}
                      className="btn-secondary text-xs py-2"
                    >
                      {tamperLoading ? 'Testing...' : 'Run tamper demonstration'}
                    </button>
                  </div>
                  <p className="text-xs text-amber-900">
                    The TAMPERED result is a separate synthetic example for explaining integrity checks. It is not this candidate’s evidence, card, or review outcome.
                  </p>
                  {tamperDemo && (
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <StatusBadge status={tamperDemo.result} />
                      <span className="text-amber-900">
                        Synthetic payload changed; candidate record unchanged: {tamperDemo.stored_record_modified ? 'NO' : 'YES'}.
                      </span>
                    </div>
                  )}
                </div>
              )}

              {selected.reviewer_comment && (
                <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-900">
                  <b>Last Reviewer Comment:</b> {selected.reviewer_comment}
                </div>
              )}

              <div className="space-y-3 pt-2 border-t border-slate-200">
                {selected.certificate && user?.role !== 'admin' ? (
                  <>
                    <p className="text-xs text-slate-600">
                      Certificate approval or rejection is completed by an admin. Send the admin your verification notes below.
                    </p>
                    <textarea
                      className="input-field h-20"
                      placeholder="What should the admin verify?"
                      value={adminRequestMessage}
                      onChange={(e) => setAdminRequestMessage(e.target.value)}
                    />
                    <div className="flex flex-wrap gap-2.5">
                      <button
                        onClick={requestAdminVerification}
                        disabled={!adminRequestMessage.trim() || selected.status !== 'pending'}
                        className="btn-primary text-sm disabled:opacity-40"
                      >
                        Send Admin Verification Request
                      </button>
                      <button onClick={() => decide('more_evidence_requested')} disabled={selected.status !== 'pending'} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-500 hover:bg-amber-600 text-white font-semibold text-sm disabled:opacity-40">
                        <HelpCircle className="w-4 h-4" /> Request Evidence
                      </button>
                    </div>
                  </>
                ) : (
                  <>
                    <textarea
                      className="input-field h-20"
                      placeholder="Record reason for your decision..."
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                    />
                    <div className="flex flex-wrap gap-2.5">
                      <button onClick={() => decide('approved')} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm cursor-pointer">
                        <CheckCircle2 className="w-4 h-4" /> Approve
                      </button>
                      <button onClick={() => decide('more_evidence_requested')} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-500 hover:bg-amber-700 text-white font-semibold text-sm cursor-pointer">
                        <HelpCircle className="w-4 h-4" /> Request Evidence
                      </button>
                      <button onClick={() => decide('rejected')} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white font-semibold text-sm cursor-pointer">
                        <XCircle className="w-4 h-4" /> Reject
                      </button>
                    </div>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
