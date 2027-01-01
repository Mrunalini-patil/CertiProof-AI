import React, { useEffect, useState } from 'react';
import { PlugZap, CheckCircle2, ShieldOff, UploadCloud, AlertCircle, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';
import { useAuth } from '../context/AuthContext';

const SAMPLE_LOCAL_JSON = `[
  {
    "session_id": "LOCAL-RINGS-901",
    "title": "PostgreSQL Partitioning Benchmark",
    "summary": "Tested range partitioning on telemetry table and documented throughput gains.",
    "activity_type": "problem_solved",
    "project_name": "SensorGrid",
    "skills": ["SQL", "PostgreSQL", "Python"],
    "duration_minutes": 85,
    "started_at": "2026-12-28T10:00:00+00:00",
    "ended_at": "2026-12-28T11:25:00+00:00",
    "tasks_completed": 3,
    "problems_solved": 2,
    "outcomes": ["partition_benchmark.md created", "Query speed improved 41%"],
    "interaction_intervals_sec": [48, 72, 61, 114, 83, 55, 92],
    "idle_ratio": 0.12,
    "paste_ratio": 0.06,
    "git_commits": 2
  }
]`;

export default function RingsConnectionPage() {
  const { user } = useAuth();
  const [status, setStatus] = useState(null);
  const [connections, setConnections] = useState([]);
  const [connectionsLoading, setConnectionsLoading] = useState(user?.role === 'admin');
  const [connectionsError, setConnectionsError] = useState('');
  const [jsonInput, setJsonInput] = useState(SAMPLE_LOCAL_JSON);
  const [feedback, setFeedback] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const loadStatus = async () => {
    const currentStatus = await api('/api/rings/status');
    setStatus(currentStatus);
    setError('');
    if (user?.role === 'admin') {
      setConnectionsLoading(true);
      try {
        setConnections(await api('/api/rings/connections'));
        setConnectionsError('');
      } catch (e) {
        setConnectionsError(e.message);
      } finally {
        setConnectionsLoading(false);
      }
    }
  };

  useEffect(() => {
    api('/api/rings/status')
      .then((currentStatus) => {
        setStatus(currentStatus);
        setError('');
      })
      .catch((e) => setError(e.message));

    if (user?.role === 'admin') {
      api('/api/rings/connections')
        .then((items) => {
          setConnections(items);
          setConnectionsError('');
        })
        .catch((e) => setConnectionsError(e.message))
        .finally(() => setConnectionsLoading(false));
    }
  }, [user?.role]);

  const handleIngest = async () => {
    setError('');
    setFeedback('');
    setLoading(true);
    try {
      const parsed = JSON.parse(jsonInput);
      const res = await api('/api/rings/ingest-local', {
        method: 'POST',
        body: { sessions: Array.isArray(parsed) ? parsed : [parsed] },
      });
      setFeedback(
        `Ingested ${res.processed} new session(s) (${res.duplicates_skipped} duplicates skipped) in ${res.processing_ms} ms. Check Evidence Explorer to inspect results.`
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={user?.role === 'admin' ? 'Rings Connections & Local Ingestion' : 'Rings Connection & Local Ingestion'}
        subtitle={user?.role === 'admin'
          ? 'Review every candidate’s connection settings and permitted data sources. Demo configuration is not a live Rings connection.'
          : 'Rings is the primary evidence source architecture. No live Rings API connection is fabricated when unavailable.'}
        badge={<DemoBadge label="DEMO ADAPTER ACTIVE" />}
        actions={user?.role === 'admin' && (
          <button onClick={() => loadStatus().catch((e) => setError(e.message))} className="btn-secondary text-xs">
            <RefreshCw className="w-4 h-4" /> Refresh connections
          </button>
        )}
      />

      {error && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>}

      {user?.role === 'admin' && (
        <section className="card-surface overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200">
            <h2 className="font-bold text-slate-900">All Candidate Connections</h2>
            <p className="text-xs text-slate-500 mt-1">Consent settings and recorded sessions; no live Rings connection is active in this demo.</p>
          </div>
          {connectionsError && <p className="mx-6 mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{connectionsError}</p>}
          {connectionsLoading ? (
            <p className="p-6 text-sm text-slate-500">Loading candidate connections...</p>
          ) : connections.length === 0 && !connectionsError ? (
            <p className="p-6 text-sm text-slate-500">No candidate connections are configured.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 font-semibold">
                  <tr>
                    <th className="text-left px-6 py-3">Candidate</th>
                    <th className="text-left px-4 py-3">Connection</th>
                    <th className="text-left px-4 py-3">Collection</th>
                    <th className="text-left px-4 py-3">Permitted Sources</th>
                    <th className="text-left px-6 py-3">Sessions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {connections.map((connection) => (
                    <tr key={connection.candidate_id}>
                      <td className="px-6 py-3">
                        <p className="font-semibold text-slate-900">{connection.candidate_name}</p>
                        <p className="text-xs text-slate-500">{connection.candidate_email}</p>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={connection.connection_status} />
                        <p className="text-[11px] text-slate-500 mt-1">
                          {connection.live_connected ? 'Live' : `${connection.mode} mode`}
                        </p>
                      </td>
                      <td className="px-4 py-3"><StatusBadge status={connection.collection_state} /></td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1">
                          {Object.entries(connection.source_permissions).map(([source, enabled]) => (
                            <span
                              key={source}
                              className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${enabled ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}
                            >
                              {source.toUpperCase()} {enabled ? 'ON' : 'OFF'}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="px-6 py-3 font-semibold">{connection.sessions_recorded}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {status && (
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 card-surface p-6 space-y-4">
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="w-11 h-11 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center">
                  <PlugZap className="w-6 h-6" />
                </div>
                <div>
                  <h2 className="font-bold text-lg text-[#0A1628]">{status.label}</h2>
                  <p className="text-xs font-mono text-slate-500">Adapter: {status.adapter}</p>
                </div>
              </div>
              <span className="px-3 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-800 text-xs font-bold">
                LIVE: NO
              </span>
            </div>

            <div className="p-4 rounded-xl bg-amber-50/70 border border-amber-200 text-sm text-amber-900 flex gap-2.5">
              <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
              <p>{status.reason}</p>
            </div>

            <div className="grid sm:grid-cols-2 gap-4 pt-2">
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
                <h3 className="text-xs font-bold uppercase text-emerald-800 mb-2 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4" /> Permitted Signals
                </h3>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {(status.supported_signals || []).map((s) => (
                    <li key={s}>• {s}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-xl border border-red-200 bg-red-50/50 p-4">
                <h3 className="text-xs font-bold uppercase text-red-800 mb-2 flex items-center gap-1.5">
                  <ShieldOff className="w-4 h-4" /> Never Collected
                </h3>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {(status.never_collects || []).map((s) => (
                    <li key={s}>• {s}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          <div className="lg:col-span-5 card-surface p-6 space-y-3">
            <h2 className="font-bold text-slate-900 flex items-center gap-2">
              <UploadCloud className="w-5 h-5 text-blue-600" /> Local Rings-Format JSON Ingestion
            </h2>
            <p className="text-xs text-slate-600">
              Drop in exported Rings-format session JSON records to run them through the real Extraction, Validation, and Fraud Detection pipeline.
            </p>
            <textarea
              className="input-field font-mono text-xs h-56"
              value={jsonInput}
              onChange={(e) => setJsonInput(e.target.value)}
            />
            {feedback && <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{feedback}</div>}
            {error && <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
            <button onClick={handleIngest} disabled={loading} className="btn-primary w-full">
              {loading ? 'Processing through Agents...' : 'Ingest & Run Verification Agents'}
            </button>
          </div>
        </div>
      )}
      {!status && !error && <p className="text-sm text-slate-500">Loading Rings connection status...</p>}
    </div>
  );
}
