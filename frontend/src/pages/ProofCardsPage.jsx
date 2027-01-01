import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CreditCard, Download, QrCode, Plus, Share2 } from 'lucide-react';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';
import { useAuth } from '../context/AuthContext';

export default function ProofCardsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [cards, setCards] = useState([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState('Proof-of-Work Evidence Card');
  const [employerName, setEmployerName] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      setCards(await api('/api/cards'));
      setErr('');
    } catch (error) {
      setErr(error.message);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    api('/api/cards')
      .then(setCards)
      .catch((error) => setErr(error.message))
      .finally(() => setLoading(false));
  }, []);

  const generate = async () => {
    setMsg(''); setErr('');
    try {
      const c = await api('/api/cards/generate', { method: 'POST', body: { title } });
      setMsg(`Generated signed card ${c.proof_id} using Ed25519 + SHA-256.`);
      await load();
    } catch (e) { setErr(e.message); }
  };

  const createShare = async (cardId) => {
    if (!employerName.trim()) return setErr('Enter an employer name to create a unique share token.');
    setErr('');
    try {
      const s = await api('/api/shares', {
        method: 'POST',
        body: { proof_card_id: cardId, employer_name: employerName.trim(), reveal_name: false, reveal_college: false },
      });
      setMsg(`Created anonymous employer token '${s.share_token}' for ${employerName}. Manage permissions in Privacy & Consent.`);
      setEmployerName('');
    } catch (e) { setErr(e.message); }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={isAdmin ? 'Candidate Proof-of-Work Cards' : 'Proof-of-Work Smart Card Generator'}
        subtitle={isAdmin
          ? 'Review proof cards issued to candidates across the platform.'
          : 'Cards include verified work claims, summarize other evidence statuses separately, and are signed with Ed25519 + SHA-256.'}
        actions={
          isAdmin
            ? <Link to="/admin" className="btn-secondary">Review Certificate Requests</Link>
            : (
              <div className="flex flex-wrap gap-2">
                <input className="input-field w-64" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Card Title" />
                <button onClick={generate} className="btn-primary">
                  <Plus className="w-4 h-4" /> Issue New Card
                </button>
              </div>
            )
        }
      />

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">{msg}</div>}
      {err && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-sm text-red-700">{err}</div>}

      {loading ? (
        <p className="text-sm text-slate-500">Loading proof cards...</p>
      ) : cards.length === 0 ? (
        <div className="card-surface p-10 text-center space-y-2">
          <CreditCard className="w-8 h-8 mx-auto text-slate-400" />
          <h3 className="font-bold text-slate-800">{isAdmin ? 'No Candidate Proof Cards Found' : 'No Approved Proof Cards Yet'}</h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto">
            {isAdmin
              ? 'Cards issued to candidates will appear here.'
              : 'Suspicious, flagged, or unverified records cannot automatically generate a verified Proof-of-Work card.'}
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {cards.map((card) => (
            <div key={card.id} className="card-surface overflow-hidden">
              <div className="bg-[#0A1628] text-white p-6 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[11px] font-bold uppercase tracking-widest text-blue-300">Signed Proof-of-Work Card</span>
                    {card.is_synthetic && <DemoBadge label="DEMO DATA" />}
                  </div>
                  <h2 className="text-2xl font-bold mt-1">{card.title}</h2>
                  <p className="font-mono text-xs text-slate-300 mt-1">ID: {card.proof_id} • Key: {card.key_id}</p>
                  {isAdmin && <p className="text-xs text-slate-300 mt-1">Candidate: {card.identity?.name || 'Unknown'}</p>}
                </div>
                <div className={`rounded-xl px-4 py-2.5 text-center text-white ${
                  card.verification_status === 'VERIFIED'
                    ? 'bg-emerald-500'
                    : card.verification_status === 'FLAGGED'
                    ? 'bg-red-600'
                    : 'bg-amber-500'
                }`}>
                  <div className="text-2xl font-extrabold leading-none">{card.authenticity_pct}%</div>
                  <div className="text-[10px] font-bold uppercase mt-1">{card.verification_status}</div>
                </div>
              </div>

              <div className="p-6 grid lg:grid-cols-12 gap-6 items-start">
                <div className="lg:col-span-8 space-y-4">
                  <div className="flex flex-wrap gap-2">
                    {(card.skills || []).map((s) => (
                      <span key={s} className="px-3 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-xs font-semibold">{s}</span>
                    ))}
                  </div>
                  <div>
                    <h3 className="text-xs font-bold uppercase text-slate-500 mb-2">Verified Work Summaries</h3>
                    <ul className="space-y-1.5 text-sm text-slate-700">
                      {(card.work_summaries || []).slice(0, 4).map((w, i) => (
                        <li key={i}>• {w}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h3 className="text-xs font-bold uppercase text-slate-500 mb-2">Evidence Status Summary</h3>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(card.evidence_status_summary || {}).map(([status, count]) => (
                        <span key={status} className="inline-flex items-center gap-2">
                          <StatusBadge status={status} />
                          <span className="text-xs text-slate-600">×{count}</span>
                        </span>
                      ))}
                    </div>
                    <p className="text-[11px] text-slate-500 mt-1">
                      Only VERIFIED sessions are included in the work claims above.
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[11px] text-slate-700 break-all">
                    <div><b>SHA-256:</b> {card.sha256_hash}</div>
                    <div className="mt-1"><b>Ed25519:</b> {card.signature_b64?.slice(0, 72)}...</div>
                  </div>
                  <div className="flex flex-wrap gap-2.5 pt-1">
                    <a href={`/api/cards/${card.proof_id}/pdf?view=anonymous`} className="btn-primary text-xs py-2">
                      <Download className="w-3.5 h-3.5" /> PDF (Identity Hidden)
                    </a>
                    <a href={`/api/cards/${card.proof_id}/pdf?view=revealed`} className="btn-navy text-xs py-2">
                      <Download className="w-3.5 h-3.5" /> PDF (Identity Revealed)
                    </a>
                    <Link to={`/verify/${card.proof_id}`} className="btn-secondary text-xs py-2">
                      <QrCode className="w-3.5 h-3.5" /> Open Recruiter Verify View
                    </Link>
                  </div>
                  {!isAdmin && (
                    <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-200">
                      <input
                        className="input-field text-xs max-w-xs"
                        placeholder="New employer name (starts anonymous)"
                        value={employerName}
                        onChange={(e) => setEmployerName(e.target.value)}
                      />
                      <button onClick={() => createShare(card.id)} className="btn-secondary text-xs py-2">
                        <Share2 className="w-3.5 h-3.5" /> Create Employer Share Token
                      </button>
                    </div>
                  )}
                </div>

                <div className="lg:col-span-4 flex flex-col items-center text-center p-4 rounded-xl bg-slate-50 border border-slate-200">
                  <img src={card.qr_data_uri} alt={`QR Code for ${card.proof_id}`} className="w-44 h-44 rounded-lg border border-slate-200 bg-white p-2" />
                  <p className="text-xs font-semibold text-slate-800 mt-3">Scan to Verify in &lt; 60 Seconds</p>
                  <p className="text-[11px] font-mono text-slate-500 mt-1 break-all">{card.verify_url}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
