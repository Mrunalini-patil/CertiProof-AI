import React, { useEffect, useState } from 'react';
import { Sparkles, Printer } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../lib/api';
import { PageHeader, StatCard } from '../components/UI';
import { useAuth } from '../context/AuthContext';

export default function YearlyStoryPage() {
  const [story, setStory] = useState(null);
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  useEffect(() => {
    api('/api/story/me').then(setStory).catch(() => {});
  }, []);

  if (!story) return <p className="text-sm text-slate-500">Loading your yearly proof story...</p>;

  return (
    <div className="space-y-6">
      <PageHeader
        title={isAdmin ? 'Platform Verified Activity' : `${story.year} Verified Proof-of-Work Story`}
        subtitle={isAdmin
          ? 'Verified candidate sessions and review activity across the platform.'
          : `Visual growth timeline for ${story.candidate} compiled strictly from VERIFIED sessions.`}
        actions={
          <button onClick={() => window.print()} className="btn-secondary print:hidden">
            <Printer className="w-4 h-4" /> Print / Save PDF
          </button>
        }
      />

      <div className="bg-[#0A1628] text-white rounded-2xl p-8 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest text-blue-300">
            <Sparkles className="w-4 h-4" /> Annual Verified Summary
          </span>
          <h2 className="text-3xl font-extrabold mt-2">{story.verified_sessions} Verified Sessions • {story.total_hours} Hours</h2>
          <p className="text-slate-300 mt-1 text-sm">Across {story.projects.length} project(s) and {story.top_skills.length} demonstrated skill area(s).</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {story.top_skills.slice(0, 4).map((s) => (
            <span key={s.skill} className="px-3 py-1 rounded-full bg-white/10 border border-white/20 text-xs font-semibold">{s.skill} ({s.count})</span>
          ))}
        </div>
      </div>

      <div className={`grid ${isAdmin ? 'sm:grid-cols-4' : 'sm:grid-cols-3'} gap-4`}>
        <StatCard label="Verified Hours" value={story.total_hours} accent="blue" />
        <StatCard label="Verified Sessions" value={`${story.verified_sessions}/${story.total_sessions}`} accent="emerald" />
        {isAdmin && <StatCard label="Needs Human Review" value={story.needs_review} accent="amber" />}
        <StatCard label="Top Skill" value={story.top_skills[0]?.skill || 'N/A'} accent="purple" />
      </div>

      {isAdmin && story.candidate_breakdown.length > 0 && (
        <div className="card-surface p-6">
          <h3 className="font-bold text-slate-900 mb-4">Candidate Activity</h3>
          <div className="divide-y divide-slate-100">
            {story.candidate_breakdown.map((candidate) => (
              <div key={candidate.candidate} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0 last:pb-0">
                <span className="font-semibold text-sm text-slate-900">{candidate.candidate}</span>
                <span className="text-sm text-slate-600">
                  {candidate.verified_sessions} verified / {candidate.total_sessions} sessions
                  {candidate.needs_review > 0 && ` • ${candidate.needs_review} needs review`}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card-surface p-6">
        <h3 className="font-bold text-slate-900 mb-4">Project Contributions</h3>
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={story.projects}>
              <XAxis dataKey="project" tick={{ fontSize: 12 }} />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="sessions" fill="#2563EB" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card-surface p-6 space-y-3">
        <h3 className="font-bold text-slate-900">Key Verified Milestones</h3>
        {story.milestones.map((m, i) => (
          <div key={i} className="flex items-start justify-between gap-4 py-3 border-b border-slate-100 last:border-0">
            <div>
              <p className="font-semibold text-sm text-slate-900">{m.title}</p>
              <p className="text-xs text-slate-500">
                {m.candidate && `${m.candidate} • `}{m.project} • {m.date}
              </p>
            </div>
            <span className="text-xs font-bold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">{m.confidence}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}
