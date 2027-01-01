import React, { useEffect, useState } from 'react';
import { FlaskConical, Play, CheckCircle2, AlertTriangle, ShieldAlert, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';

export default function VerificationTestLabPage() {
  const [scenarios, setScenarios] = useState([]);
  const [activeRun, setActiveRun] = useState(null);
  const [history, setHistory] = useState([]);
  const [running, setRunning] = useState('');
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [historyError, setHistoryError] = useState('');

  const load = async () => {
    try {
      const [sc, hist] = await Promise.all([api('/api/lab/scenarios'), api('/api/lab/runs')]);
      setScenarios(sc);
      setHistory(hist);
      if (!activeRun && hist.length > 0) setActiveRun(hist[0]);
      setHistoryError('');
      setHistoryLoaded(true);
    } catch (error) {
      setHistoryError(error.message);
      setHistoryLoaded(true);
      throw error;
    }
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const runScenario = async (key) => {
    setRunning(key);
    setHistoryError('');
    try {
      const res = await api(`/api/lab/run/${key}`, { method: 'POST' });
      setActiveRun(res);
      const hist = await api('/api/lab/runs');
      setHistory(hist);
    } catch (e) {
      setHistoryError(e.message);
      alert(e.message);
    } finally {
      setRunning('');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Verification Test Lab"
        subtitle="Generate controlled synthetic activity logs and run them through the EXACT SAME 4-agent pipeline used for Rings sessions. Zero hardcoded outcomes."
        badge={<DemoBadge label="SYNTHETIC_TEST_DATA BENCHMARK" />}
        actions={
          <button onClick={() => load().catch(() => {})} className="btn-secondary text-xs">
            <RefreshCw className="w-4 h-4" /> Refresh history
          </button>
        }
      />
      {historyError && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          Could not load evaluation history: {historyError}
        </div>
      )}

      {/* Three selectable test scenarios */}
      <div className="grid md:grid-cols-3 gap-5">
        {scenarios.map((s) => {
          const isGenuine = s.key === 'genuine_worker';
          const isPadded = s.key === 'padded_profile';
          const Icon = isGenuine ? CheckCircle2 : isPadded ? AlertTriangle : ShieldAlert;
          const accent = isGenuine ? 'text-emerald-600 bg-emerald-50' : isPadded ? 'text-amber-600 bg-amber-50' : 'text-red-600 bg-red-50';
          return (
            <div key={s.key} className="card-surface p-5 flex flex-col gap-3">
              <div className="flex items-start gap-3">
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${accent}`}>
                  <Icon className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="font-bold text-slate-900 text-sm">{s.title}</h2>
                  <p className="text-[11px] font-mono text-slate-500">Ground truth: {s.ground_truth}</p>
                </div>
              </div>
              <p className="text-xs text-slate-600 flex-1">{s.description}</p>
              <button
                onClick={() => runScenario(s.key)}
                disabled={Boolean(running)}
                className="btn-primary w-full text-xs py-2"
              >
                <Play className="w-3.5 h-3.5" />
                {running === s.key ? 'Running Pipeline...' : 'Generate & Verify Logs'}
              </button>
            </div>
          );
        })}
      </div>

      {/* Active run comparison */}
      {activeRun && (
        <div className="card-surface p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-slate-200">
            <div>
              <span className="text-xs font-bold uppercase text-indigo-600">Side-by-Side Expected vs Actual</span>
              <h2 className="text-xl font-bold text-[#0A1628]">{activeRun.persona_label}</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                {activeRun.records_count} synthetic logs evaluated in {activeRun.processing_ms} ms
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <div className="text-right">
                <span className="block text-[10px] font-semibold uppercase text-slate-400">Expected</span>
                <StatusBadge status={activeRun.expected_decision} />
              </div>
              <div className="text-right">
                <span className="block text-[10px] font-semibold uppercase text-slate-400">Actual Agent Output</span>
                <StatusBadge status={activeRun.final_decision} />
              </div>
              <span className={`px-3 py-1 rounded-full text-xs font-bold border ${activeRun.matched_expectation ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-red-50 text-red-700 border-red-200'}`}>
                {activeRun.matched_expectation ? 'MATCHED' : 'MISMATCH'}
              </span>
            </div>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase text-slate-500">Per-Session Agent Findings</h3>
            {(activeRun.agent_findings?.record_decisions || []).map((rd, i) => (
              <div key={i} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <span className="font-mono text-xs font-bold text-slate-800">{rd.session_id}</span>
                  <div className="flex items-center gap-2 text-xs">
                    <span>Conf: <b>{rd.confidence_score}%</b></span>
                    <span>Risk: <b>{rd.risk_score}/100</b></span>
                    <StatusBadge status={rd.status} />
                  </div>
                </div>
                <p className="text-xs text-slate-700">{rd.explanation}</p>
                {(rd.fraud?.findings || []).length > 0 && (
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {rd.fraud.findings.map((f, j) => (
                      <span key={j} className="px-2 py-0.5 rounded bg-red-50 border border-red-200 text-[11px] font-mono text-red-700">
                        {f.code}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase text-slate-500 mb-2">Original Generated Logs (Unmodified Input)</h3>
            <pre className="p-3 rounded-xl bg-[#0A1628] text-blue-100 text-[11px] overflow-x-auto max-h-60">
              {JSON.stringify(activeRun.raw_logs, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* Historical bench runs */}
      <div className="card-surface overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center gap-2">
          <FlaskConical className="w-4 h-4 text-blue-600" />
          <h2 className="font-bold text-slate-900">Evaluation Run History ({history.length})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 font-semibold">
              <tr>
                <th className="text-left px-6 py-3">Run Time</th>
                <th className="text-left px-6 py-3">Scenario</th>
                <th className="text-left px-4 py-3">Expected</th>
                <th className="text-left px-4 py-3">Actual</th>
                <th className="text-left px-4 py-3">Avg Conf</th>
                <th className="text-left px-4 py-3">Max Risk</th>
                <th className="text-left px-6 py-3">Match</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((h) => (
                <tr key={h.id} onClick={() => setActiveRun(h)} className="hover:bg-slate-50 cursor-pointer">
                  <td className="px-6 py-3 text-xs text-slate-500 whitespace-nowrap">{new Date(h.created_at).toLocaleString()}</td>
                  <td className="px-6 py-3 font-medium text-slate-900">{h.persona_label}</td>
                  <td className="px-4 py-3"><StatusBadge status={h.expected_decision} /></td>
                  <td className="px-4 py-3"><StatusBadge status={h.final_decision} /></td>
                  <td className="px-4 py-3">{h.confidence_score}%</td>
                  <td className="px-4 py-3">{h.risk_score}/100</td>
                  <td className="px-6 py-3 font-bold text-xs">{h.matched_expectation ? '✓ YES' : '✗ NO'}</td>
                </tr>
              ))}
              {history.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-6 py-8 text-center text-sm text-slate-500">
                    {!historyLoaded
                      ? 'Loading evaluation history...'
                      : historyError
                      ? 'History is unavailable. Use Refresh history to try again.'
                      : 'No evaluation runs yet. Run one of the scenarios above to create the first history entry.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
