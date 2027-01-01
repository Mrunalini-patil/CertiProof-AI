import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import AppLayout from './components/AppLayout';

import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import CandidateDashboard from './pages/CandidateDashboard';
import RingsConnectionPage from './pages/RingsConnectionPage';
import AgentActivityPage from './pages/AgentActivityPage';
import EvidenceExplorerPage from './pages/EvidenceExplorerPage';
import VerificationResultsPage from './pages/VerificationResultsPage';
import CertificatesPage from './pages/CertificatesPage';
import ReviewerPortalPage from './pages/ReviewerPortalPage';
import EscalationsPage from './pages/EscalationsPage';
import PrivacyConsentPage from './pages/PrivacyConsentPage';
import ProofCardsPage from './pages/ProofCardsPage';
import RecruiterVerifyPage from './pages/RecruiterVerifyPage';
import EmployerSearchPage from './pages/EmployerSearchPage';
import MetricsPage from './pages/MetricsPage';
import YearlyStoryPage from './pages/YearlyStoryPage';
import VerificationTestLabPage from './pages/VerificationTestLabPage';
import AdminPage from './pages/AdminPage';

function ProtectedShell({ children, roles }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading CertiProof AI...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    return (
      <AppLayout>
        <div className="card-surface p-8 text-center">
          <h2 className="text-lg font-bold text-slate-900">Access Restricted</h2>
          <p className="text-sm text-slate-600 mt-1">
            This portal requires role: <b>{roles.join(' or ')}</b>. You are signed in as <b>{user.role}</b>.
          </p>
        </div>
      </AppLayout>
    );
  }
  return <AppLayout>{children}</AppLayout>;
}

function PublicShell({ children }) {
  return <AppLayout>{children}</AppLayout>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />

          {/* Publicly accessible Recruiter, Search & Metrics portals */}
          <Route path="/verify" element={<PublicShell><RecruiterVerifyPage /></PublicShell>} />
          <Route path="/verify/:proofId" element={<PublicShell><RecruiterVerifyPage /></PublicShell>} />
          <Route path="/search" element={<PublicShell><EmployerSearchPage /></PublicShell>} />
          <Route path="/metrics" element={<PublicShell><MetricsPage /></PublicShell>} />
          <Route path="/test-lab" element={<ProtectedShell roles={['admin']}><VerificationTestLabPage /></ProtectedShell>} />

          {/* Role-protected portals */}
          <Route path="/dashboard" element={<ProtectedShell roles={['candidate', 'admin']}><CandidateDashboard /></ProtectedShell>} />
          <Route path="/rings" element={<ProtectedShell roles={['candidate', 'reviewer', 'admin']}><RingsConnectionPage /></ProtectedShell>} />
          <Route path="/agent" element={<ProtectedShell roles={['candidate', 'admin']}><AgentActivityPage /></ProtectedShell>} />
          <Route path="/evidence" element={<ProtectedShell roles={['candidate', 'reviewer', 'admin']}><EvidenceExplorerPage /></ProtectedShell>} />
          <Route path="/verification" element={<ProtectedShell roles={['candidate', 'reviewer', 'admin']}><VerificationResultsPage /></ProtectedShell>} />
          <Route path="/certificates" element={<ProtectedShell roles={['candidate', 'reviewer', 'admin']}><CertificatesPage /></ProtectedShell>} />
          <Route path="/privacy" element={<ProtectedShell roles={['candidate', 'admin']}><PrivacyConsentPage /></ProtectedShell>} />
          <Route path="/cards" element={<ProtectedShell roles={['candidate', 'admin']}><ProofCardsPage /></ProtectedShell>} />
          <Route path="/story" element={<ProtectedShell roles={['candidate', 'admin']}><YearlyStoryPage /></ProtectedShell>} />
          <Route path="/reviewer" element={<ProtectedShell roles={['reviewer', 'admin']}><ReviewerPortalPage /></ProtectedShell>} />
          <Route path="/escalations" element={<ProtectedShell roles={['candidate', 'reviewer', 'admin']}><EscalationsPage /></ProtectedShell>} />
          <Route path="/admin" element={<ProtectedShell roles={['admin']}><AdminPage /></ProtectedShell>} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
