import React, { useEffect, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import {
  ShieldCheck,
  ShieldAlert,
  QrCode,
  Search,
  CheckCircle2,
  AlertTriangle,
  Globe,
  Send,
  Download,
  Lock,
} from 'lucide-react';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';

export default function RecruiterVerifyPage() {
  const { proofId: paramId } = useParams();
  const [searchParams] = useSearchParams();
  const tokenParam = searchParams.get('token') || '';

  const [inputId, setInputId] = useState(paramId || '');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  // Multilingual state
  const [lang, setLang] = useState('en');
  const [summary, setSummary] = useState(null);

  // Request access state
  const [empName, setEmpName] = useState('');
  const [empReason, setEmpReason] = useState('');
  const [reqMsg, setReqMsg] = useState('');

  const verify = async (pid, tok = tokenParam) => {
    if (!pid) return;
    setLoading(true);
    try {
      const url = tok ? `/api/verify/${encodeURIComponent(pid)}?token=${encodeURIComponent(tok)}` : `/api/verify/${encodeURIComponent(pid)}`;
      const res = await api(url);
      setData(res);
      if (res.card) {
        const s = await api(`/api/summaries/${encodeURIComponent(pid)}?lang=${lang}`);
        setSummary(s);
      } else {
        setSummary(null);
      }
    } catch (e) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setInputId(paramId || '');
    if (paramId) {
      verify(paramId, tokenParam);
    } else {
      setData(null);
      setSummary(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paramId, tokenParam]);

  useEffect(() => {
    if (data?.card?.proof_id) {
      api(`/api/summaries/${encodeURIComponent(data.card.proof_id)}?lang=${lang}`)
        .then(setSummary)
        .catch(() => {});
    }
  }, [lang, data?.card?.proof_id]);

  const submitAccessRequest = async (e) => {
    e.preventDefault();
    if (!data?.card?.proof_id || !empName.trim()) return;
    try {
      await api('/api/access-requests', {
        method: 'POST',
        body: {
          proof_id: data.card.proof_id,
          employer_name: empName,
          requested_fields: ['name', 'email'],
          reason: empReason || 'Interested in scheduling a technical interview.',
        },
      });
      setReqMsg('Identity access request submitted to the candidate.');
      setEmpName(''); setEmpReason('');
    } catch (err) { setReqMsg(err.message); }
  };

  const card = data?.card;
  const integrity = data?.integrity;
  const isAuthentic = integrity?.result === 'AUTHENTIC';

  return (
    <div className="space-y-6">
      <PageHeader
        title="Recruiter Instant Verification (< 60 Seconds)"
        subtitle="Enter a Proof ID or open a QR smart-card link to independently verify SHA-256 hash integrity, Ed25519 signature validity, and selective disclosure."
        badge={<DemoBadge label="CRYPTOGRAPHICALLY LIVE" />}
      />

      {/* Lookup Bar */}
      <div className="card-surface p-4 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center">
        <div className="relative flex-1">
          <QrCode className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            className="input-field pl-10 font-mono"
            placeholder="Enter a Proof ID (e.g. CP-2027-AARAV-01 or CP-2027-NITIN-01)"
            value={inputId}
            onChange={(e) => setInputId(e.target.value)}
          />
        </div>
        <button onClick={() => verify(inputId, '')} disabled={loading} className="btn-primary">
          <Search className="w-4 h-4" />
          {loading ? 'Verifying...' : 'Verify Proof Card'}
        </button>
      </div>
      {!paramId && !data && (
        <p className="text-xs text-slate-500">
          Demo cards: Aarav CP-2027-AARAV-01, Nitin CP-2027-NITIN-01. Riya has flagged evidence but no issued proof card.
        </p>
      )}

      {data?.token_warning && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-sm text-amber-900">
          <b>Token Notice:</b> {data.token_warning}
        </div>
      )}

      {/* Prominent Integrity Banner */}
      {integrity && (
        <div
          className={`rounded-2xl p-6 border-2 flex flex-col md:flex-row md:items-center justify-between gap-4 ${
            isAuthentic
              ? 'bg-emerald-50 border-emerald-300 text-emerald-950'
              : integrity.result === 'TAMPERED'
              ? 'bg-red-50 border-red-300 text-red-950'
              : 'bg-slate-100 border-slate-300 text-slate-900'
          }`}
        >
          <div className="flex items-start gap-4">
            <div className={`w-12 h-12 rounded-xl flex items-center justify-center shrink-0 ${isAuthentic ? 'bg-emerald-600 text-white' : 'bg-red-600 text-white'}`}>
              {isAuthentic ? <ShieldCheck className="w-7 h-7" /> : <ShieldAlert className="w-7 h-7" />}
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-widest opacity-75">
                Verified in {data.verification_ms} ms
              </p>
              <h2 className="text-2xl font-extrabold mt-0.5">
                RECORD INTEGRITY: {integrity.result}
              </h2>
              <p className="text-sm opacity-90 mt-1">
                {card
                  ? `NOT TAMPERED: ${integrity.hash_matches && integrity.signature_valid ? 'YES' : 'NO'} • Audience: ${card.audience} • Evidence Status: ${card.verification_status} (${card.authenticity_pct}%)`
                  : integrity.reason}
              </p>
            </div>
          </div>
          {card && (
            <div className="flex flex-wrap gap-2">
              <a
                href={`/api/cards/${card.proof_id}/pdf${tokenParam ? `?token=${tokenParam}` : '?view=anonymous'}`}
                className="btn-secondary text-xs py-2"
              >
                <Download className="w-3.5 h-3.5" /> PDF Card
              </a>
            </div>
          )}
        </div>
      )}

      {card && (
        <>
          <div className="grid lg:grid-cols-12 gap-6">
            {/* Main card details */}
            <div className="lg:col-span-8 space-y-5">
              <div className="card-surface p-6 space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-slate-200">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-blue-600 font-bold">{card.proof_id}</span>
                      {card.is_synthetic && <DemoBadge label="DEMONSTRATION DATA" />}
                    </div>
                    <h3 className="text-xl font-bold text-[#0A1628] mt-1">{card.title}</h3>
                  </div>
                  <div className="bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-2 text-center">
                    <div className="text-2xl font-extrabold text-emerald-700 leading-none">{card.authenticity_pct}%</div>
                    <div className="text-[10px] font-bold uppercase text-emerald-700 mt-1">Authenticity</div>
                  </div>
                </div>

                {/* Selective disclosure identity panel */}
                <div className="grid sm:grid-cols-3 gap-3 text-sm">
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                    <span className="text-[11px] uppercase font-semibold text-slate-500 flex items-center gap-1">
                      <Lock className="w-3 h-3" /> Candidate Name
                    </span>
                    <p className={`font-bold mt-0.5 ${card.identity?.is_name_revealed ? 'text-slate-900' : 'text-slate-500 italic'}`}>
                      {card.identity?.name}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                    <span className="text-[11px] uppercase font-semibold text-slate-500">College</span>
                    <p className={`font-bold mt-0.5 ${card.identity?.is_college_revealed ? 'text-slate-900' : 'text-slate-500 italic'}`}>
                      {card.identity?.college}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                    <span className="text-[11px] uppercase font-semibold text-slate-500">Contact Email</span>
                    <p className={`font-bold mt-0.5 text-xs sm:text-sm break-words ${card.identity?.is_email_revealed ? 'text-slate-900' : 'text-slate-500 italic'}`}>
                      {card.identity?.email}
                    </p>
                  </div>
                </div>

                <div>
                  <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Verified Skills</h4>
                  <div className="flex flex-wrap gap-2">
                    {(card.skills || []).map((s) => (
                      <span key={s} className="px-3 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-xs font-semibold">{s}</span>
                    ))}
                  </div>
                </div>

                <div>
                  <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Verified Work Summaries</h4>
                  <ul className="space-y-1.5 text-sm text-slate-700">
                    {(card.work_summaries || []).map((w, i) => (
                      <li key={i}>• {w}</li>
                    ))}
                  </ul>
                </div>

                <div>
                  <h4 className="text-xs font-bold uppercase text-slate-500 mb-2">Certificates Attached</h4>
                  {(card.certificate_refs || []).length === 0 ? (
                    <p className="text-xs text-slate-500">None attached or hidden by candidate preference.</p>
                  ) : (
                    <div className="space-y-2">
                      {card.certificate_refs.map((c) => (
                        <div key={c.id} className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                          <span><b>{c.issuer}</b> — {c.course_title}</span>
                          <StatusBadge status={c.issuer_verification_status} />
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 font-mono text-[11px] text-slate-700 space-y-1 break-all">
                  <div><b>Key ID:</b> {card.key_id} (Fingerprint: {card.public_key_fingerprint})</div>
                  <div><b>SHA-256:</b> {card.sha256_hash}</div>
                  <div><b>Hash Match:</b> {integrity.hash_matches ? 'YES' : 'NO'} • <b>Ed25519 Signature Valid:</b> {integrity.signature_valid ? 'YES' : 'NO'}</div>
                </div>
              </div>

              {/* Multilingual Summary (Bhashini Adapter + Fallback) */}
              {summary && (
                <div className="card-surface p-6 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h3 className="font-bold text-slate-900 flex items-center gap-2">
                      <Globe className="w-5 h-5 text-blue-600" /> Multilingual Skill Summary
                    </h3>
                    <div className="flex gap-1.5">
                      {[
                        { k: 'en', label: 'English' },
                        { k: 'mr', label: 'मराठी' },
                        { k: 'hi', label: 'हिन्दी' },
                      ].map((opt) => (
                        <button
                          key={opt.k}
                          onClick={() => setLang(opt.k)}
                          className={`px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer border ${
                            lang === opt.k ? 'bg-[#2563EB] text-white border-[#2563EB]' : 'bg-white text-slate-700 border-slate-200'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="space-y-2 text-sm text-slate-700 bg-slate-50 p-4 rounded-xl border border-slate-200">
                    <p className="font-bold text-[#0A1628]">{summary.headline}</p>
                    <p>{summary.demonstrated}</p>
                    <p className="text-xs text-slate-600">{summary.supporting_evidence}</p>
                    <p className="text-xs text-amber-800">{summary.uncertain}</p>
                    <p className="text-xs text-slate-500 italic">{summary.does_not_establish}</p>
                  </div>
                  <p className="text-[11px] text-slate-400">
                    Source: {summary.adapter_status?.provider} ({summary.source})
                  </p>
                </div>
              )}
            </div>

            {/* Right Sidebar: QR, Proves/Does Not Prove, Request Identity */}
            <div className="lg:col-span-4 space-y-5">
              <div className="card-surface p-5 text-center">
                <img src={card.qr_data_uri} alt="Verification QR" className="w-40 h-40 mx-auto rounded-lg border border-slate-200 p-1.5 bg-white" />
                <p className="text-xs font-semibold text-slate-800 mt-2">Direct QR Smart-Card Link</p>
                <p className="text-[11px] font-mono text-slate-500 break-words mt-1 leading-relaxed">{card.verify_url}</p>
              </div>

              <div className="card-surface p-5 space-y-3">
                <h3 className="text-sm font-bold text-emerald-800 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4" /> What This Record Proves
                </h3>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {(card.what_it_proves || []).map((x, i) => <li key={i}>• {x}</li>)}
                </ul>
                <hr className="border-slate-200" />
                <h3 className="text-sm font-bold text-amber-800 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4" /> What This Does Not Prove
                </h3>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {(card.what_it_does_not_prove || []).map((x, i) => <li key={i}>• {x}</li>)}
                </ul>
              </div>

              <form onSubmit={submitAccessRequest} className="card-surface p-5 space-y-3">
                <h3 className="text-sm font-bold text-slate-900">Request Additional Identity Info</h3>
                <input className="input-field text-xs" placeholder="Your company name" value={empName} onChange={(e) => setEmpName(e.target.value)} required />
                <textarea className="input-field text-xs h-16" placeholder="Reason for request..." value={empReason} onChange={(e) => setEmpReason(e.target.value)} />
                <button type="submit" className="btn-secondary w-full text-xs">
                  <Send className="w-3.5 h-3.5" /> Send Request to Candidate
                </button>
                {reqMsg && <p className="text-xs text-emerald-700">{reqMsg}</p>}
              </form>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
