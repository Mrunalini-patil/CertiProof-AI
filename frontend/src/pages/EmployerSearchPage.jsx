import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, ShieldCheck, EyeOff } from 'lucide-react';
import { api } from '../lib/api';
import { DemoBadge, PageHeader, StatusBadge } from '../components/UI';

export default function EmployerSearchPage() {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('ALL');
  const [results, setResults] = useState([]);
  const [error, setError] = useState('');

  const runSearch = async (skill = '', selectedStatus = 'ALL') => {
    setError('');
    const params = new URLSearchParams({ skill });
    if (selectedStatus !== 'ALL') params.set('status', selectedStatus);
    try {
      const data = await api(`/api/search/candidates?${params.toString()}`);
      setResults(data.results || []);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => { runSearch(''); }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Skill-First Employer Search"
        subtitle="Browse consenting candidates’ cards by demonstrated skills and review status. College filtering and ranking are disabled by design."
        badge={<DemoBadge label="NO COLLEGE BIAS" />}
      />

      <form
        onSubmit={(e) => { e.preventDefault(); runSearch(query, status); }}
        className="card-surface p-4 flex flex-col sm:flex-row gap-3"
      >
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            className="input-field pl-10"
            placeholder="Filter by demonstrated skill (e.g. Python, SQL, FastAPI)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <select
          className="input-field sm:w-56"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            runSearch(query, e.target.value);
          }}
          aria-label="Filter cards by review status"
        >
          <option value="ALL">All card statuses</option>
          <option value="VERIFIED">Verified</option>
          <option value="NEEDS_HUMAN_REVIEW">Needs human review</option>
          <option value="FLAGGED">Flagged</option>
          <option value="REJECTED">Rejected</option>
        </select>
        <button type="submit" className="btn-primary">Search Cards</button>
      </form>

      {error && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>}

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
        {results.map((r) => (
          <div key={r.proof_id} className="card-surface p-5 flex flex-col gap-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="font-bold text-slate-900">{r.title}</h2>
                <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                  <EyeOff className="w-3 h-3" /> {r.candidate_display}
                </p>
              </div>
              <StatusBadge status={r.verification_status} />
            </div>
            <p className="text-xs text-slate-600">
              Card integrity: <StatusBadge status={r.integrity_result} /> • Authenticity score: {r.authenticity_pct}%
            </p>
            <div className="flex flex-wrap gap-2 text-[11px]">
              {Object.entries(r.evidence_status_summary || {}).map(([evidenceStatus, count]) => (
                <span key={evidenceStatus} className="inline-flex items-center gap-1.5">
                  <StatusBadge status={evidenceStatus} /> ×{count}
                </span>
              ))}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {(r.skills || []).map((s) => (
                <span key={s} className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200 text-xs font-semibold">{s}</span>
              ))}
            </div>
            <p className="text-[11px] text-slate-500 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> {r.college_policy}
            </p>
            <Link to={`/verify/${r.proof_id}`} className="btn-navy text-xs mt-auto">
              Verify Proof Card →
            </Link>
          </div>
        ))}
        {!error && results.length === 0 && (
          <div className="md:col-span-2 lg:col-span-3 card-surface p-10 text-center text-sm text-slate-500">
            No shared cards match these filters. Candidates appear here only after enabling both recruiter sharing and skill discovery.
          </div>
        )}
      </div>
    </div>
  );
}
