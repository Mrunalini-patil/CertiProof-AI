import React from 'react';
import { CheckCircle2, AlertTriangle, ShieldAlert, Clock, XCircle, Sparkles } from 'lucide-react';

export function StatusBadge({ status, size = 'sm' }) {
  const s = String(status || '').toUpperCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  let Icon = Clock;

  if (s === 'VERIFIED' || s === 'AUTHENTIC' || s === 'PASS' || s === 'APPROVED' || s === 'CONFIRMED' || s === 'ACTIVE') {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
    Icon = CheckCircle2;
  } else if (s === 'FLAGGED' || s === 'TAMPERED' || s === 'FAIL' || s === 'REJECTED') {
    cls = 'bg-red-50 text-red-700 border-red-200';
    Icon = ShieldAlert;
  } else if (s.includes('REVIEW') || s === 'PENDING' || s === 'PENDING_ISSUER' || s === 'AWAITING_CONSENT' || s === 'UNVERIFIED' || s === 'UNANSWERED' || s === 'MORE_EVIDENCE_REQUESTED' || s === 'ESCALATED') {
    cls = 'bg-amber-50 text-amber-800 border-amber-200';
    Icon = AlertTriangle;
  } else if (s === 'UNVERIFIABLE') {
    cls = 'bg-slate-100 text-slate-700 border-slate-300';
    Icon = XCircle;
  }

  const pad = size === 'lg' ? 'px-3.5 py-1.5 text-sm' : 'px-2.5 py-0.5 text-xs';
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border font-semibold whitespace-nowrap ${pad} ${cls}`}>
      <Icon className={size === 'lg' ? 'w-4 h-4' : 'w-3.5 h-3.5'} />
      {s.replaceAll('_', ' ')}
    </span>
  );
}

export function DemoBadge({ label = 'SIMULATED DEMO DATA' }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 px-2.5 py-0.5 text-[11px] font-semibold whitespace-nowrap">
      <Sparkles className="w-3 h-3" />
      {label}
    </span>
  );
}

export function PageHeader({ title, subtitle, badge, actions }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold text-[#0A1628]">{title}</h1>
          {badge}
        </div>
        {subtitle && <p className="text-sm text-slate-600 mt-1 max-w-3xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="card-surface p-10 text-center flex flex-col items-center">
      {Icon && (
        <div className="w-12 h-12 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center mb-3">
          <Icon className="w-6 h-6" />
        </div>
      )}
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="text-sm text-slate-500 mt-1 max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function StatCard({ label, value, sub, icon: Icon, accent = 'blue' }) {
  const map = {
    blue: 'bg-blue-50 text-blue-600',
    emerald: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    red: 'bg-red-50 text-red-600',
    purple: 'bg-purple-50 text-purple-600',
    navy: 'bg-slate-100 text-[#0A1628]',
  };
  return (
    <div className="card-surface p-5 flex items-start justify-between gap-3">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
        <p className="text-2xl font-bold text-[#0A1628] mt-1">{value}</p>
        {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
      </div>
      {Icon && (
        <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${map[accent] || map.blue}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  );
}
