import React, { useEffect, useState } from 'react';
import { Cpu, Play, Pause, ShieldOff, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';

export default function AgentActivityPage() {
  const [runs, setRuns] = useState([]);
  const [consent, setConsent] = useState(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [r, c] = await Promise.all([api('/api/agent/runs'), api('/api/consent')]);
    setRuns(r);
    setConsent(c.settings);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const runAgent = async () => {
    setBusy(true); setMsg(''); setErr('');
    try {
      const res = await api('/api/agent/run', { method: 'POST' });
      setMsg(`Run #${res.id}: collected ${res.records_collected}, processed ${res.records_processed}, skipped ${res.duplicates_skipped} duplicates (${res.processing_ms} ms).`);
      await load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  const setState = async (collection_state) => {
    setBusy(true); setMsg(''); setErr('');
    try {
      await api('/api/consent', { method: 'PUT', body: { collection_state, ...(collection_state === 'active' ? { rings_enabled: true, ai_validation_enabled: true } : {}) } });
      setMsg(`Collection state updated to ${collection_state.toUpperCase()}.`);
      await load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Autonomous Evidence Agent"
        subtitle="Runs on explicit consent to collect permitted session metadata, skip duplicate events, and trigger Agents 1–3 automatically."
        badge={<DemoBadge label="CONSENT-GATED" />}
        actions={
          <>
            <button onClick={() => setState('paused')} disabled={busy} className="btn-secondary text-xs">
              <Pause className="w-3.5 h-3.5" /> Pause
            </button>
            <button onClick={() => setState('active')} disabled={busy} className="btn-secondary text-xs">
              <RefreshCw className="w-3.5 h-3.5" /> Resume
            </button>
            <button onClick={() => setState('revoked')} disabled={busy} className="btn-secondary text-xs text-red-700 border-red-200 hover:bg-red-50">
              <ShieldOff className="w-3.5 h-3.5" /> Revoke
            </button>
            <button onClick={runAgent} disabled={busy} className="btn-primary">
              <Play className="w-4 h-4" /> Start Agent Run
            </button>
          </>
        }
      />

      {msg && <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">{msg}</div>}
      {err && <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-sm text-red-700">{err}</div>}

      <div className="grid sm:grid-cols-3 gap-4">
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase text-slate-500">Agent State</p>
          <div className="mt-2"><StatusBadge status={consent?.collection_state || 'paused'} size="lg" /></div>
        </div>
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase text-slate-500">Total Runs Recorded</p>
          <p className="text-2xl font-bold text-[#0A1628] mt-1">{runs.length}</p>
        </div>
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase text-slate-500">Primary Adapter</p>
          <p className="text-sm font-bold text-amber-700 mt-2">RingsDemoAdapter (Simulated)</p>
        </div>
      </div>

      <div className="card-surface overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center gap-2">
          <Cpu className="w-4 h-4 text-blue-600" />
          <h2 className="font-bold text-slate-900">Agent Execution History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 font-semibold">
              <tr>
                <th className="text-left px-6 py-3">Run</th>
                <th className="text-left px-4 py-3">Source</th>
                <th className="text-left px-4 py-3">Collected</th>
                <th className="text-left px-4 py-3">Processed</th>
                <th className="text-left px-4 py-3">Duplicates Skipped</th>
                <th className="text-left px-4 py-3">Time</th>
                <th className="text-left px-6 py-3">Outcomes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => (
                <tr key={r.id}>
                  <td className="px-6 py-3 font-mono text-xs">#{r.id} ({r.trigger})</td>
                  <td className="px-4 py-3 text-xs">{r.source}</td>
                  <td className="px-4 py-3">{r.records_collected}</td>
                  <td className="px-4 py-3 font-semibold">{r.records_processed}</td>
                  <td className="px-4 py-3">{r.duplicates_skipped}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{r.processing_ms} ms</td>
                  <td className="px-6 py-3 text-xs">
                    <span className="text-emerald-700 font-semibold mr-2">V: {r.summary?.VERIFIED || 0}</span>
                    <span className="text-amber-700 font-semibold mr-2">R: {r.summary?.NEEDS_HUMAN_REVIEW || 0}</span>
                    <span className="text-red-700 font-semibold">F: {r.summary?.FLAGGED || 0}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
