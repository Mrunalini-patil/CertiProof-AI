import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  ShieldCheck,
  LayoutDashboard,
  Cpu,
  FolderSearch,
  CheckSquare,
  FileBadge2,
  ClipboardCheck,
  Building2,
  Lock,
  CreditCard,
  QrCode,
  Search,
  BarChart3,
  Sparkles,
  FlaskConical,
  PlugZap,
  LogOut,
  Menu,
  X,
  RotateCcw,
  Settings,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';

const NAV_GROUPS = [
  {
    label: 'Workspace',
    items: [
      { to: '/dashboard', label: 'Candidate Dashboard', icon: LayoutDashboard, roles: ['candidate', 'admin'] },
      { to: '/rings', label: 'Rings Connection', icon: PlugZap, roles: ['candidate', 'admin', 'reviewer'] },
      { to: '/agent', label: 'Autonomous Agent', icon: Cpu, roles: ['candidate', 'admin'] },
      { to: '/evidence', label: 'Evidence Explorer', icon: FolderSearch, roles: ['candidate', 'reviewer', 'admin'] },
      { to: '/verification', label: 'AI Verification Results', icon: CheckSquare, roles: ['candidate', 'reviewer', 'admin'] },
      { to: '/certificates', label: 'Certificates & OCR', icon: FileBadge2, roles: ['candidate', 'reviewer', 'admin'] },
      { to: '/privacy', label: 'Privacy & Consent', icon: Lock, roles: ['candidate', 'admin'] },
      { to: '/cards', label: 'Proof-of-Work Cards', icon: CreditCard, roles: ['candidate', 'admin'] },
      { to: '/story', label: 'Yearly Story', icon: Sparkles, roles: ['candidate', 'admin'] },
    ],
  },
  {
    label: 'Trust & Review',
    items: [
      { to: '/reviewer', label: 'Human Review Portal', icon: ClipboardCheck, roles: ['reviewer', 'admin'] },
      { to: '/escalations', label: 'Issuer Escalation', icon: Building2, roles: ['candidate', 'reviewer', 'admin'] },
      { to: '/test-lab', label: 'Verification Test Lab', icon: FlaskConical, roles: ['admin'] },
    ],
  },
  {
    label: 'Recruiter & Analytics',
    roles: ['recruiter', 'reviewer', 'admin'],
    items: [
      { to: '/verify', label: 'Recruiter Verify (<60s)', icon: QrCode, public: true },
      { to: '/search', label: 'Employer Skill Search', icon: Search, public: true },
      { to: '/metrics', label: 'Validation Metrics', icon: BarChart3, public: true },
      { to: '/admin', label: 'Admin & Policies', icon: Settings, roles: ['admin'] },
    ],
  },
];

export default function AppLayout({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const handleResetDemo = async () => {
    if (!confirm('Reset the demo database back to the clean initial state for INCURSION 2027?')) return;
    setResetting(true);
    try {
      await api('/api/demo/reset', { method: 'POST' });
      await logout();
      navigate('/login');
    } catch (e) {
      alert(e.message);
    } finally {
      setResetting(false);
    }
  };

  const visibleGroups = NAV_GROUPS
    .filter((group) => !group.roles || (user && group.roles.includes(user.role)))
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => item.public || (user && item.roles?.includes(user.role))),
    }))
    .filter((group) => group.items.length > 0);

  return (
    <div className="min-h-screen flex bg-[#F4F7FB]">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-[#0A1628] text-slate-200 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-white/10">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#2563EB] flex items-center justify-center shadow-sm">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <div>
              <span className="font-display font-bold text-white text-base leading-none block">CertiProof AI</span>
              <span className="text-[10px] text-blue-300 font-medium tracking-wider uppercase">INCURSION 2027</span>
            </div>
          </Link>
          <button className="lg:hidden text-slate-400 hover:text-white" onClick={() => setOpen(false)}>
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
          {visibleGroups.map((group) => (
            <div key={group.label}>
              <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                {group.label}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={() => setOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                          isActive
                            ? 'bg-[#2563EB] text-white'
                            : 'text-slate-300 hover:bg-white/8 hover:text-white'
                        }`
                      }
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-white/10 space-y-2">
          <button
            onClick={handleResetDemo}
            disabled={resetting}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-amber-200 bg-white/5 hover:bg-white/10 transition-colors cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            {resetting ? 'Resetting...' : 'Reset Demo Data'}
          </button>

          {user ? (
            <div className="rounded-lg bg-white/5 p-3">
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-white truncate">{user.full_name}</p>
                  <p className="text-[11px] text-blue-300 uppercase font-medium">{user.role}</p>
                </div>
                <button
                  onClick={handleLogout}
                  title="Sign out"
                  className="p-1.5 rounded-md text-slate-400 hover:text-white hover:bg-white/10 cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            </div>
          ) : (
            <Link to="/login" className="btn-primary w-full text-xs py-2">
              Sign In / Demo Roles
            </Link>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-white border-b border-slate-200 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button className="lg:hidden p-1.5 rounded-lg hover:bg-slate-100" onClick={() => setOpen(true)}>
              <Menu className="w-5 h-5 text-slate-700" />
            </button>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-[11px] font-semibold text-amber-800">
                Rings Demo Mode (No Live API Connected)
              </span>
              <span className="hidden sm:inline-flex items-center gap-1 text-xs text-slate-500">
                • Ed25519 + SHA-256 Active
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <Link to="/verify/CP-2027-AARAV-01" className="text-xs font-semibold text-[#2563EB] hover:underline hidden sm:inline">
              Quick Verify Demo Card →
            </Link>
            <Link to="/login" className="text-xs font-semibold text-slate-600 hover:text-slate-900 bg-slate-100 px-3 py-1.5 rounded-lg">
              {user ? `Switch Role (${user.role})` : 'Sign In'}
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto animate-fade-in">
          {children}
        </main>
      </div>

      {open && <div className="fixed inset-0 bg-black/40 z-30 lg:hidden" onClick={() => setOpen(false)} />}
    </div>
  );
}
