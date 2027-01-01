import React from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldCheck,
  QrCode,
  Cpu,
  Lock,
  FlaskConical,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  EyeOff,
  FileSearch,
  Building2,
} from 'lucide-react';

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#F4F7FB]">
      {/* Top Navbar */}
      <header className="bg-[#0A1628] text-white border-b border-white/10">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#2563EB] flex items-center justify-center">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <span className="font-display font-bold text-lg tracking-tight">CertiProof AI</span>
            <span className="hidden sm:inline-block ml-2 text-[11px] font-semibold px-2 py-0.5 rounded bg-white/10 text-blue-200">
              INCURSION 2027
            </span>
          </div>
          <nav className="flex items-center gap-4 text-sm font-medium">
            <Link to="/verify/CP-2027-AARAV-01" className="text-slate-300 hover:text-white transition-colors hidden sm:inline">
              Verify Demo Card
            </Link>
            <Link to="/test-lab" className="text-slate-300 hover:text-white transition-colors hidden sm:inline">
              Test Lab
            </Link>
            <Link to="/search" className="text-slate-300 hover:text-white transition-colors hidden md:inline">
              Skill Search
            </Link>
            <Link to="/login" className="btn-primary py-2 px-4 text-sm">
              Launch Demo
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero Section */}
      <section className="bg-[#0A1628] text-white relative overflow-hidden">
        <div className="max-w-7xl mx-auto px-6 py-20 lg:py-24 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7">
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-extrabold leading-[1.08] tracking-tight">
              Proof built from real work — verifiable in under 60 seconds.
            </h1>
            <p className="text-lg text-slate-300 mt-6 max-w-2xl leading-relaxed">
              Self-reported skills and portfolios are easy to fabricate. CertiProof AI autonomously collects
              consent-authorized work-session evidence from Rings, screens for padded or scripted fake activity,
              protects candidate identity by default, and issues cryptographically signed Ed25519 QR smart cards.
            </p>
            <div className="flex flex-wrap gap-3.5 mt-8">
              <Link to="/login" className="btn-primary text-base px-6 py-3">
                Enter Demo Portal
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/verify/CP-2027-AARAV-01"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-white font-semibold transition-colors"
              >
                <QrCode className="w-4 h-4" />
                Verify Aarav&apos;s Card Now
              </Link>
              <Link
                to="/test-lab"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl text-blue-200 hover:text-white font-semibold transition-colors"
              >
                <FlaskConical className="w-4 h-4" />
                Open Test Lab
              </Link>
            </div>
            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 mt-8 text-xs text-slate-400">
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> Ed25519 + SHA-256 Verified</span>
              <span className="flex items-center gap-1.5"><EyeOff className="w-3.5 h-3.5 text-blue-400" /> Name & College Hidden by Default</span>
              <span className="flex items-center gap-1.5"><Lock className="w-3.5 h-3.5 text-purple-400" /> Granular Consent Controls</span>
            </div>
          </div>

          {/* Preview Smart Card */}
          <div className="lg:col-span-5">
            <div className="bg-white text-[#0F172A] rounded-2xl shadow-2xl p-6 border border-slate-200">
              <div className="flex items-start justify-between gap-4 pb-4 border-b border-slate-200">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-blue-600">Verified Proof-of-Work Card</span>
                  <h2 className="text-lg font-bold text-[#0A1628] mt-0.5">Python &amp; SQL Engineering</h2>
                  <p className="font-mono text-xs text-slate-500 mt-1">CP-2027-AARAV-01</p>
                </div>
                <div className="bg-emerald-50 border border-emerald-200 rounded-xl px-3 py-2 text-center shrink-0">
                  <div className="text-xl font-extrabold text-emerald-700 leading-none">96%</div>
                  <div className="text-[10px] font-bold text-emerald-700 mt-1 uppercase">Verified</div>
                </div>
              </div>
              <div className="mt-4 space-y-2.5 text-sm">
                <div className="flex items-center justify-between py-1.5 px-3 rounded-lg bg-slate-50">
                  <span className="text-slate-500">Candidate Identity</span>
                  <span className="font-semibold text-slate-800">Anonymous (Hidden)</span>
                </div>
                <div className="flex items-center justify-between py-1.5 px-3 rounded-lg bg-slate-50">
                  <span className="text-slate-500">College</span>
                  <span className="font-semibold text-slate-800">Excluded by Policy</span>
                </div>
                <div className="flex items-center justify-between py-1.5 px-3 rounded-lg bg-slate-50">
                  <span className="text-slate-500">Signature Status</span>
                  <span className="font-semibold text-emerald-700">Ed25519 AUTHENTIC</span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2 mt-4">
                {['Python', 'FastAPI', 'SQL', 'PostgreSQL', 'Testing'].map((skill) => (
                  <span key={skill} className="px-2.5 py-1 rounded-md bg-blue-50 text-blue-700 border border-blue-200 text-xs font-semibold">
                    {skill}
                  </span>
                ))}
              </div>
              <div className="mt-5 pt-4 border-t border-slate-200 flex items-center justify-between">
                <span className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 px-2.5 py-1 rounded-md font-medium">
                  Demo / Simulated Rings Records
                </span>
                <Link to="/verify/CP-2027-AARAV-01" className="text-xs font-bold text-blue-600 hover:underline">
                  Inspect Card →
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Four-Agent Pipeline */}
      <section className="max-w-7xl mx-auto px-6 py-16">
        <div className="max-w-2xl mb-10">
          <h2 className="text-3xl font-bold text-[#0A1628]">Four Independent Verification Agents</h2>
          <p className="text-slate-600 mt-2">
            Both Rings workspace sessions and synthetic test-bench logs pass through the exact same transparent pipeline — never hardcoded verdicts.
          </p>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            { icon: Cpu, title: '1. Extraction Agent', desc: 'Structures permitted session metadata, outcomes, tasks, skills, and source provenance.' },
            { icon: FileSearch, title: '2. Validation Agent', desc: 'Verifies timestamp consistency, overlaps, completeness, and separates direct proof from inferred claims.' },
            { icon: AlertTriangle, title: '3. Fraud Detection Agent', desc: 'Flags scripted regular intervals, padded idle sessions, duplicate loops, and rapid quiz retry bursts.' },
            { icon: Building2, title: '4. Certificate Agent', desc: 'Extracts OCR metadata, checks duplicate IDs, and routes uncertain certificates to consent-based issuer escalation.' },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="card-surface p-6 card-surface-hover">
                <div className="w-10 h-10 rounded-xl bg-blue-50 text-[#2563EB] flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">{item.title}</h3>
                <p className="text-sm text-slate-600 mt-2 leading-relaxed">{item.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Radical Honesty Band */}
      <section className="max-w-7xl mx-auto px-6 pb-20">
        <div className="grid md:grid-cols-2 gap-6">
          <div className="card-surface p-7">
            <h3 className="text-lg font-bold text-emerald-800 flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5" /> What This Record Proves
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-slate-700">
              <li>• Cryptographic integrity: the signed JSON payload has not been modified.</li>
              <li>• Signing key provenance via active Ed25519 public key fingerprint.</li>
              <li>• Evidence passed documented validation and anomaly detection rules.</li>
              <li>• Employer received only candidate-approved fields enforced server-side.</li>
            </ul>
          </div>
          <div className="card-surface p-7">
            <h3 className="text-lg font-bold text-amber-800 flex items-center gap-2">
              <AlertTriangle className="w-5 h-5" /> What This Record Does Not Prove
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-slate-700">
              <li>• Absolute certainty that the candidate wrote every line unaided.</li>
              <li>• Zero plagiarism or copying from external sources.</li>
              <li>• Certificate authenticity without explicit issuer confirmation.</li>
              <li>• Real-world work when labelled as demo / synthetic Rings data.</li>
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
