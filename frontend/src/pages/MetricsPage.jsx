import React, { useEffect, useState } from 'react';
import { BarChart3, CheckCircle2, AlertTriangle, ShieldAlert, Clock } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatCard } from '../components/UI';

export default function MetricsPage() {
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    api('/api/metrics').then(setMetrics).catch(() => {});
  }, []);

  if (!metrics) return <p className="text-sm text-slate-500">Loading live metrics...</p>;
  const sb = metrics.synthetic_benchmark;
  const evData = Object.entries(metrics.evidence_status_counts || {}).map(([name, value]) => ({ name: name.replaceAll('_', ' '), value }));
  const sigData = Object.entries(metrics.signature_verifications || {}).map(([name, value]) => ({ name, value }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Validation & Evaluation Metrics"
        subtitle="Computed strictly from persisted Verification Test Lab runs and real database events — never fabricated real-world accuracy."
        badge={<DemoBadge label="SYNTHETIC BENCHMARK ONLY" />}
      />

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Lab Validation Accuracy" value={`${sb.validation_accuracy}%`} sub={`${sb.total_runs} labelled test runs`} icon={CheckCircle2} accent="emerald" />
        <StatCard label="False Positive Rate" value={`${sb.false_positive_rate}%`} sub="Genuine wrongly flagged" icon={AlertTriangle} accent="amber" />
        <StatCard label="False Negative Rate" value={`${sb.false_negative_rate}%`} sub="Padded/fake missed" icon={ShieldAlert} accent="red" />
        <StatCard label="Avg Verify Time" value={`${metrics.avg_recruiter_verification_ms} ms`} sub="Recruiter signature check" icon={Clock} accent="blue" />
      </div>

      <div className="grid sm:grid-cols-3 gap-4">
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase text-slate-500">Genuine Accepted</p>
          <p className="text-2xl font-bold text-emerald-700 mt-1">{sb.genuine_accepted} / {sb.genuine_total}</p>
        </div>
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase text-slate-500">Padded Profiles Flagged</p>
          <p className="text-2xl font-bold text-amber-700 mt-1">{sb.padded_flagged} / {sb.padded_total}</p>
        </div>
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase text-slate-500">Scripted Fakes Flagged</p>
          <p className="text-2xl font-bold text-red-700 mt-1">{sb.scripted_flagged} / {sb.scripted_total}</p>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="card-surface p-6">
          <h2 className="font-bold text-slate-900 mb-4 flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-blue-600" /> Evidence Decisions Breakdown
          </h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={evData}>
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {evData.map((d, i) => (
                    <Cell key={i} fill={d.name === 'VERIFIED' ? '#10B981' : d.name === 'FLAGGED' ? '#EF4444' : '#F59E0B'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-6">
          <h2 className="font-bold text-slate-900 mb-4">Signature Verification Results</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sigData}>
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {sigData.map((d, i) => (
                    <Cell key={i} fill={d.name === 'AUTHENTIC' ? '#2563EB' : d.name === 'TAMPERED' ? '#EF4444' : '#64748B'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card-surface p-6 space-y-2">
        <h2 className="font-bold text-slate-900">Methodology &amp; Limitations</h2>
        <p className="text-sm text-slate-700">{sb.methodology}</p>
        <p className="text-xs text-slate-500">
          Average fields disclosed to recruiters: <b>{metrics.avg_fields_disclosed}</b> • Pending human reviews: <b>{metrics.reviews_pending}</b> / {metrics.reviews_total}
        </p>
      </div>
    </div>
  );
}
