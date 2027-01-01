import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  Cpu,
  CreditCard,
  Lock,
  Play,
  PlugZap,
  FileBadge2,
} from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { DemoBadge, PageHeader, StatCard, StatusBadge } from '../components/UI';

export default function CandidateDashboard() {
  const { user } = useAuth();
  const [evidence, setEvidence] = useState([]);
  const [cards, setCards] = useState([]);
  const [certificates, setCertificates] = useState([]);
  const [consent, setConsent] = useState(null);
  const [running, setRunning] = useState(false);
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [ev, cr, cn, certs] = await Promise.all([
      api('/api/evidence'),
      api('/api/cards'),
      api('/api/consent'),
      api('/api/certificates'),
    ]);
    setEvidence(ev);
    setCards(cr);
    setConsent(cn.settings);
    setCertificates(certs);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const handleRunAgent = async () => {
    setRunning(true);
    setMsg('');
    try {
      const res = await api('/api/agent/run', { method: 'POST' });
      setMsg(
        `Agent run complete: ${res.records_collected} session(s) scanned, ${res.records_processed} newly processed, ${res.duplicates_skipped} duplicates skipped.`
      );
      await load();
    } catch (e) {
      setMsg(`Blocked: ${e.message}`);
    } finally {
      setRunning(false);
    }
  };

  const verified = evidence.filter((e) => e.status === 'VERIFIED').length;
  const review = evidence.filter((e) => e.status === 'NEEDS_HUMAN_REVIEW').length;
  const flagged = evidence.filter((e) => e.status === 'FLAGGED').length;
  const verifiedCertificates = certificates.filter((certificate) => certificate.status === 'VERIFIED').length;
  const certificatesNeedingReview = certificates.filter((certificate) => certificate.status === 'NEEDS_HUMAN_REVIEW').length;

  const skillMap = {};
  evidence.forEach((ev) => {
    (ev.skills || []).forEach((s) => {
      skillMap[s] = (skillMap[s] || 0) + 1;
    });
  });
  const skillChart = Object.entries(skillMap).map(([name, count]) => ({ name, count }));
  const palette = ['#2563EB', '#0A1628', '#6D28D9', '#0EA5E9', '#10B981', '#F59E0B'];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome, ${user?.full_name || 'Candidate'}`}
        subtitle="Manage consent-authorized Rings session collection, inspect AI verification results, and issue signed Proof-of-Work smart cards."
        badge={<DemoBadge label="RINGS DEMO ADAPTER" />}
        actions={
          <>
            <Link to="/privacy" className="btn-secondary">
              <Lock className="w-4 h-4" /> Privacy Controls
            </Link>
            <button onClick={handleRunAgent} disabled={running} className="btn-primary">
              <Play className="w-4 h-4" />
              {running ? 'Running Agent...' : 'Run Autonomous Agent'}
            </button>
          </>
        }
      />

      {msg && (
        <div
          className={`p-3.5 rounded-xl border text-sm font-medium ${
            msg.startsWith('Blocked')
              ? 'bg-red-50 border-red-200 text-red-700'
              : 'bg-blue-50 border-blue-200 text-blue-800'
          }`}
        >
          {msg}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard label="Verified Sessions" value={verified} sub="Eligible for Proof Cards" icon={CheckCircle2} accent="emerald" />
        <StatCard label="Needs Review" value={review} sub="Pending human audit" icon={AlertTriangle} accent="amber" />
        <StatCard label="Flagged Records" value={flagged} sub="Anomaly signals detected" icon={ShieldAlert} accent="red" />
        <StatCard label="Signed Proof Cards" value={cards.length} sub="Ed25519 + SHA-256 active" icon={CreditCard} accent="blue" />
        <StatCard label="Verified Certificates" value={verifiedCertificates} sub={`${certificatesNeedingReview} awaiting review`} icon={FileBadge2} accent="purple" />
      </div>

      {/* Consent & Skills Grid */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 card-surface p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-bold text-slate-900">Observed Skills by Session Count</h2>
            <span className="text-xs text-slate-500">From extracted evidence</span>
          </div>
          {skillChart.length === 0 ? (
            <p className="text-sm text-slate-500 py-10 text-center">Run the autonomous agent to populate skill signals.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={skillChart}>
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                    {skillChart.map((_, idx) => (
                      <Cell key={idx} fill={palette[idx % palette.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="lg:col-span-5 card-surface p-6 flex flex-col justify-between gap-4">
          <div>
            <h2 className="font-bold text-slate-900 mb-3 flex items-center gap-2">
              <PlugZap className="w-4 h-4 text-blue-600" /> Collection Status
            </h2>
            <div className="space-y-2.5 text-sm">
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-600">Primary Source</span>
                <span className="font-semibold text-amber-700">Rings Demo Adapter</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-600">Agent State</span>
                <StatusBadge status={consent?.collection_state || 'paused'} />
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-600">AI Validation Consent</span>
                <span className={`font-semibold ${consent?.ai_validation_enabled ? 'text-emerald-700' : 'text-red-600'}`}>
                  {consent?.ai_validation_enabled ? 'Authorized' : 'Disabled'}
                </span>
              </div>
              <div className="flex justify-between py-2">
                <span className="text-slate-600">Employer Skill Discovery</span>
                <span className={`font-semibold ${consent?.discoverable_by_skill ? 'text-emerald-700' : 'text-slate-500'}`}>
                  {consent?.discoverable_by_skill ? 'Opted In' : 'Hidden'}
                </span>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/rings" className="btn-secondary text-xs py-2 flex-1">Configure Rings</Link>
            <Link to="/cards" className="btn-navy text-xs py-2 flex-1">Manage Cards</Link>
          </div>
        </div>
      </div>

      {/* Recent Evidence */}
      <div className="card-surface overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <Cpu className="w-4 h-4 text-blue-600" /> Recent Evidence Sessions
          </h2>
          <Link to="/evidence" className="text-xs font-semibold text-blue-600 hover:underline">
            Explore All →
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 font-semibold">
              <tr>
                <th className="text-left px-6 py-3">Session</th>
                <th className="text-left px-4 py-3">Source</th>
                <th className="text-left px-4 py-3">Duration</th>
                <th className="text-left px-4 py-3">Confidence</th>
                <th className="text-left px-4 py-3">Risk</th>
                <th className="text-left px-6 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {evidence.slice(0, 6).map((ev) => (
                <tr key={ev.id} className="hover:bg-slate-50/70">
                  <td className="px-6 py-3">
                    <p className="font-semibold text-slate-900">{ev.title}</p>
                    <p className="text-xs font-mono text-slate-500">{ev.session_id}</p>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{ev.source}</td>
                  <td className="px-4 py-3 text-slate-700">{Math.round(ev.duration_minutes)} min</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{ev.confidence_score}%</td>
                  <td className="px-4 py-3 font-semibold text-slate-700">{ev.fraud_result?.risk_score ?? 0}/100</td>
                  <td className="px-6 py-3"><StatusBadge status={ev.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
