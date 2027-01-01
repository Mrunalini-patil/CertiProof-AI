import React, { useEffect, useState } from 'react';
import { Lock, EyeOff, Eye, Building2, Copy, Ban } from 'lucide-react';
import { api } from '../lib/api';
import { PageHeader } from '../components/UI';

function Toggle({ label, desc, checked, onChange }) {
  return (
    <label className="flex items-start justify-between gap-4 py-3 border-b border-slate-100 last:border-0 cursor-pointer">
      <div>
        <span className="text-sm font-semibold text-slate-900 block">{label}</span>
        {desc && <span className="text-xs text-slate-500">{desc}</span>}
      </div>
      <input
        type="checkbox"
        checked={Boolean(checked)}
        onChange={(e) => onChange(e.target.checked)}
        className="w-4 h-4 mt-1 accent-[#2563EB] cursor-pointer"
      />
    </label>
  );
}

export default function PrivacyConsentPage() {
  const [consent, setConsent] = useState(null);
  const [privacy, setPrivacy] = useState(null);
  const [shares, setShares] = useState([]);
  const [audit, setAudit] = useState([]);
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [c, p, s, a] = await Promise.all([
      api('/api/consent'),
      api('/api/privacy'),
      api('/api/shares'),
      api('/api/disclosure-audit'),
    ]);
    setConsent(c.settings);
    setPrivacy(p);
    setShares(s);
    setAudit(a);
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const updateConsent = async (patch) => {
    setConsent((prev) => ({ ...prev, ...patch }));
    await api('/api/consent', { method: 'PUT', body: patch });
    setMsg('Collection consent updated & logged.');
    load();
  };

  const updatePrivacy = async (patch) => {
    setPrivacy((prev) => ({ ...prev, ...patch }));
    await api('/api/privacy', { method: 'PUT', body: patch });
    setMsg('Default identity privacy settings saved.');
    load();
  };

  const updateShare = async (id, patch) => {
    await api(`/api/shares/${id}`, { method: 'PUT', body: patch });
    setMsg('Employer-specific disclosure updated — other employers are NOT affected.');
    load();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Privacy & Selective Disclosure Control Centre"
        subtitle="Identity is hidden by default and enforced server-side. Revealing your name to Employer A never reveals it to Employer B."
      />

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">{msg}</div>}

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Collection consent */}
        <div className="card-surface p-6">
          <h2 className="font-bold text-slate-900 mb-2 flex items-center gap-2">
            <Lock className="w-4 h-4 text-blue-600" /> Data Collection Authorizations
          </h2>
          <p className="text-xs text-slate-500 mb-3">Never collects keystrokes, passwords, private source code, or screen recordings.</p>
          {consent && (
            <>
              <Toggle label="Rings Workspace Metadata" desc="Primary session timing, tasks, workflows, and outcomes." checked={consent.rings_enabled} onChange={(v) => updateConsent({ rings_enabled: v })} />
              <Toggle label="Browser Learning Activity" desc="Permitted course & quiz session metadata." checked={consent.browser_enabled} onChange={(v) => updateConsent({ browser_enabled: v })} />
              <Toggle label="IDE Session Metadata" desc="Non-content session timings & outcomes only." checked={consent.ide_enabled} onChange={(v) => updateConsent({ ide_enabled: v })} />
              <Toggle label="Git Commit Metadata" desc="Commit counts & timestamps without private code." checked={consent.git_enabled} onChange={(v) => updateConsent({ git_enabled: v })} />
              <Toggle label="Send Evidence for AI Validation" desc="Allow Extraction, Validation & Fraud agents to score sessions." checked={consent.ai_validation_enabled} onChange={(v) => updateConsent({ ai_validation_enabled: v })} />
              <Toggle label="Share Verified Proof Cards with Recruiters" desc="Allow authorized verification lookups." checked={consent.recruiter_sharing_enabled} onChange={(v) => updateConsent({ recruiter_sharing_enabled: v })} />
              <Toggle label="Allow Skill-Only Employer Discovery" desc="Never exposes or ranks by college." checked={consent.discoverable_by_skill} onChange={(v) => updateConsent({ discoverable_by_skill: v })} />
            </>
          )}
        </div>

        {/* Default identity settings */}
        <div className="card-surface p-6">
          <h2 className="font-bold text-slate-900 mb-2 flex items-center gap-2">
            <EyeOff className="w-4 h-4 text-purple-600" /> Default Public QR Identity Visibility
          </h2>
          <p className="text-xs text-slate-500 mb-3">Default settings hide name, college, and contact email until explicitly revealed.</p>
          {privacy && (
            <>
              <Toggle label="Full Name" checked={privacy.show_name} onChange={(v) => updatePrivacy({ show_name: v })} />
              <Toggle label="College / University" checked={privacy.show_college} onChange={(v) => updatePrivacy({ show_college: v })} />
              <Toggle label="Email Address" checked={privacy.show_email} onChange={(v) => updatePrivacy({ show_email: v })} />
              <Toggle label="Verified Skills" checked={privacy.show_skills} onChange={(v) => updatePrivacy({ show_skills: v })} />
              <Toggle label="Learning History" checked={privacy.show_learning_history} onChange={(v) => updatePrivacy({ show_learning_history: v })} />
              <Toggle label="Project Summaries" checked={privacy.show_project_summaries} onChange={(v) => updatePrivacy({ show_project_summaries: v })} />
              <Toggle label="Activity Duration" checked={privacy.show_duration} onChange={(v) => updatePrivacy({ show_duration: v })} />
              <Toggle label="Certificate Information" checked={privacy.show_certificates} onChange={(v) => updatePrivacy({ show_certificates: v })} />
            </>
          )}
        </div>
      </div>

      {/* Employer-specific permissions */}
      <div className="card-surface p-6 space-y-4">
        <div>
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <Building2 className="w-5 h-5 text-blue-600" /> Employer-Specific Access Tokens
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Demo Step 20–22: Reveal your Name to Employer A below, then open both Employer A and Employer B links to verify Employer B remains anonymous!
          </p>
        </div>
        <div className="grid md:grid-cols-2 gap-4">
          {shares.map((s) => (
            <div key={s.id} className={`rounded-xl border p-4 space-y-3 ${s.revoked ? 'bg-red-50/40 border-red-200' : 'bg-slate-50 border-slate-200'}`}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-bold text-sm text-slate-900">{s.employer_name}</h3>
                  <p className="text-[11px] font-mono text-slate-500">{s.share_token}</p>
                </div>
                {s.revoked && <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-red-100 text-red-700">REVOKED</span>}
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  disabled={s.revoked}
                  onClick={() => updateShare(s.id, { reveal_name: !s.reveal_name })}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer flex items-center gap-1.5 ${
                    s.reveal_name ? 'bg-emerald-50 border-emerald-300 text-emerald-800' : 'bg-white border-slate-300 text-slate-700'
                  }`}
                >
                  {s.reveal_name ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
                  Name: {s.reveal_name ? 'REVEALED' : 'HIDDEN'}
                </button>
                <button
                  disabled={s.revoked}
                  onClick={() => updateShare(s.id, { reveal_college: !s.reveal_college })}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer ${
                    s.reveal_college ? 'bg-emerald-50 border-emerald-300 text-emerald-800' : 'bg-white border-slate-300 text-slate-700'
                  }`}
                >
                  College: {s.reveal_college ? 'REVEALED' : 'HIDDEN'}
                </button>
                <button
                  disabled={s.revoked}
                  onClick={() => updateShare(s.id, { reveal_email: !s.reveal_email })}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer ${
                    s.reveal_email ? 'bg-emerald-50 border-emerald-300 text-emerald-800' : 'bg-white border-slate-300 text-slate-700'
                  }`}
                >
                  Email: {s.reveal_email ? 'REVEALED' : 'HIDDEN'}
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200">
                <a
                  href={`/verify/${s.proof_id}?token=${s.share_token}`}
                  className="btn-primary text-xs py-1.5 px-3"
                >
                  Preview Link →
                </a>
                <button
                  onClick={() => { navigator.clipboard?.writeText(`${window.location.origin}/verify/${s.proof_id}?token=${s.share_token}`); setMsg('Share URL copied!'); }}
                  className="btn-secondary text-xs py-1.5 px-3"
                >
                  <Copy className="w-3.5 h-3.5" /> Copy
                </button>
                <button
                  onClick={() => updateShare(s.id, { revoked: !s.revoked })}
                  className="btn-secondary text-xs py-1.5 px-3 text-red-700 border-red-200"
                >
                  <Ban className="w-3.5 h-3.5" /> {s.revoked ? 'Restore' : 'Revoke'}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Audit log */}
      <div className="card-surface overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200">
          <h2 className="font-bold text-slate-900">Disclosure Audit Log</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500 font-semibold">
              <tr>
                <th className="text-left px-6 py-2.5">Action</th>
                <th className="text-left px-4 py-2.5">Employer / Audience</th>
                <th className="text-left px-4 py-2.5">Fields Disclosed</th>
                <th className="text-left px-6 py-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {audit.map((a) => (
                <tr key={a.id}>
                  <td className="px-6 py-2.5 font-mono font-semibold text-slate-800">{a.action}</td>
                  <td className="px-4 py-2.5">{a.employer_name}</td>
                  <td className="px-4 py-2.5">{(a.fields_disclosed || []).join(', ')}</td>
                  <td className="px-6 py-2.5 text-slate-500">{new Date(a.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
