import React, { useEffect, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { ShieldCheck, ArrowRight, UserCheck, ClipboardCheck, QrCode, Settings } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';

const ROLE_ROUTE = {
  candidate: '/dashboard',
  reviewer: '/reviewer',
  recruiter: '/verify',
  admin: '/admin',
};

const ROLE_ICON = {
  candidate: UserCheck,
  reviewer: ClipboardCheck,
  recruiter: QrCode,
  admin: Settings,
};

const showLocalDemoPassword = import.meta.env.VITE_SHOW_DEMO_PASSWORD !== 'false';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [accounts, setAccounts] = useState([]);
  const [email, setEmail] = useState('aarav@demo.certiproof.in');
  const [password, setPassword] = useState(showLocalDemoPassword ? 'demo1234' : '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api('/api/auth/demo-accounts').then(setAccounts).catch(() => {});
  }, []);

  const handleLogin = async (targetEmail, targetPassword) => {
    setError('');
    setLoading(true);
    try {
      const user = await login(targetEmail, targetPassword);
      navigate(ROLE_ROUTE[user.role] || '/dashboard');
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F4F7FB] flex flex-col">
      <header className="bg-[#0A1628] text-white h-16 px-6 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#2563EB] flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-white" />
          </div>
          <span className="font-display font-bold text-lg">CertiProof AI</span>
        </Link>
        <Link to="/" className="text-sm text-slate-300 hover:text-white">← Back to Home</Link>
      </header>

      <div className="flex-1 max-w-6xl w-full mx-auto px-6 py-12 grid lg:grid-cols-12 gap-8 items-start">
        {/* Manual login form */}
        <div className="lg:col-span-5 card-surface p-7">
          <h1 className="text-2xl font-bold text-[#0A1628]">Sign In to CertiProof AI</h1>
          <p className="text-sm text-slate-600 mt-1">
            {showLocalDemoPassword
              ? <>Use any seeded account below (password: <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono text-xs">demo1234</code>).</>
              : 'Enter the configured demo password, then choose a seeded account.'}
          </p>

          <form
            className="mt-6 space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              handleLogin(email, password);
            }}
          >
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Email Address</label>
              <input
                type="email"
                className="input-field"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
              <input
                type="password"
                className="input-field"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
            <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
              {loading ? 'Signing in...' : 'Sign In'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        </div>

        {/* Demo role quick picker */}
        <div className="lg:col-span-7 space-y-4">
          <div>
            <h2 className="text-lg font-bold text-[#0A1628]">One-Click Demo Role Selection</h2>
            <p className="text-sm text-slate-600">
              Jump straight into the INCURSION 2027 demonstration personas and portals.
            </p>
          </div>
          <div className="grid sm:grid-cols-2 gap-3.5">
            {accounts.map((acc) => {
              const Icon = ROLE_ICON[acc.role] || UserCheck;
              const tagColor =
                acc.persona_tag === 'genuine'
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : acc.persona_tag === 'suspicious'
                  ? 'bg-red-50 text-red-700 border-red-200'
                  : acc.persona_tag === 'uncertain'
                  ? 'bg-amber-50 text-amber-800 border-amber-200'
                  : 'bg-blue-50 text-blue-700 border-blue-200';
              return (
                <button
                  key={acc.email}
                  onClick={() => handleLogin(acc.email, password)}
                  disabled={loading || !password}
                  className="card-surface card-surface-hover p-4 text-left flex flex-col gap-2 cursor-pointer"
                >
                  <div className="flex items-start justify-between gap-2 w-full">
                    <div className="flex items-center gap-2.5">
                      <div className="w-9 h-9 rounded-lg bg-[#0A1628] text-white flex items-center justify-center shrink-0">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div>
                        <p className="font-bold text-sm text-slate-900">{acc.full_name}</p>
                        <p className="text-[11px] font-mono text-slate-500">{acc.email}</p>
                      </div>
                    </div>
                  </div>
                  <p className="text-xs text-slate-600">{acc.headline}</p>
                  <div className="flex items-center justify-between mt-auto pt-1">
                    <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold uppercase ${tagColor}`}>
                      {acc.role} {acc.persona_tag && acc.persona_tag !== 'staff' ? `• ${acc.persona_tag}` : ''}
                    </span>
                    <span className="text-xs font-semibold text-blue-600">Enter →</span>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
