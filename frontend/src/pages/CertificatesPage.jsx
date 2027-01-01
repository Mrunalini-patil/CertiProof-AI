import React, { useEffect, useState } from 'react';
import { FileBadge2, UploadCloud, AlertTriangle } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { PageHeader, StatusBadge } from '../components/UI';

export default function CertificatesPage() {
  const { user } = useAuth();
  const [certs, setCerts] = useState([]);
  const [file, setFile] = useState(null);
  const [issuer, setIssuer] = useState('');
  const [courseTitle, setCourseTitle] = useState('');
  const [certIdCode, setCertIdCode] = useState('');
  const [issueDate, setIssueDate] = useState('');
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const load = () => api('/api/certificates').then(setCerts).catch(() => {});
  useEffect(() => { load(); }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return setMsg('Please choose a PDF, image, or text certificate file.');
    setBusy(true); setMsg('');
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('issuer', issuer);
      fd.append('candidate_name', user?.full_name || '');
      fd.append('certificate_id_code', certIdCode);
      fd.append('issue_date', issueDate);
      fd.append('course_title', courseTitle);
      await api('/api/certificates/upload', { method: 'POST', body: fd });
      setMsg('Certificate uploaded & analyzed by Agent 4. Routed to human review / issuer escalation.');
      setFile(null); setIssuer(''); setCourseTitle(''); setCertIdCode(''); setIssueDate('');
      await load();
    } catch (err) {
      setMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Certificate Upload & Validation"
        subtitle="Agent 4 extracts OCR metadata, detects missing fields and duplicate IDs, and flags editing clues. Appearance checks alone never prove authenticity."
      />

      <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-sm text-amber-900 flex gap-2.5">
        <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
        <p>
          <b>Important Limitation:</b> Document OCR and layout checks cannot establish certificate authenticity. Independent issuer confirmation (with candidate consent) is required.
        </p>
      </div>

      {user?.role === 'candidate' && (
        <form onSubmit={handleUpload} className="card-surface p-6 space-y-4">
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <UploadCloud className="w-5 h-5 text-blue-600" /> Upload Certificate for Screening
          </h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">File (PDF / PNG / JPG / TXT)</label>
              <input type="file" className="input-field text-xs" accept=".pdf,.png,.jpg,.jpeg,.txt" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Issuer (optional if in PDF text)</label>
              <input className="input-field" placeholder="e.g. IBM SkillsBuild" value={issuer} onChange={(e) => setIssuer(e.target.value)} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Certificate ID</label>
              <input className="input-field" placeholder="e.g. IBM-DS-2026-9941" value={certIdCode} onChange={(e) => setCertIdCode(e.target.value)} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Course / Credential Title</label>
              <input className="input-field" placeholder="e.g. Applied SQL & Python" value={courseTitle} onChange={(e) => setCourseTitle(e.target.value)} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Issue Date</label>
              <input type="date" className="input-field" value={issueDate} onChange={(e) => setIssueDate(e.target.value)} />
            </div>
            <div className="flex items-end">
              <button type="submit" disabled={busy} className="btn-primary w-full">
                {busy ? 'Analyzing...' : 'Upload & Run Agent 4'}
              </button>
            </div>
          </div>
          {msg && <p className="text-sm text-blue-800 bg-blue-50 border border-blue-200 rounded-lg p-3">{msg}</p>}
        </form>
      )}

      <div className="grid md:grid-cols-2 gap-5">
        {certs.map((c) => (
          <div key={c.id} className="card-surface p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <FileBadge2 className="w-5 h-5 text-blue-600 shrink-0" />
                <div>
                  <h3 className="font-bold text-slate-900 text-sm">{c.course_title || c.filename}</h3>
                  <p className="text-xs text-slate-500">{c.issuer || 'Unknown Issuer'} • ID: {c.certificate_id_code || 'Missing'}</p>
                </div>
              </div>
              <StatusBadge status={c.status} />
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">Issue Date: <b>{c.issue_date || 'MISSING'}</b></span>
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">Issuer Check: <b className="uppercase">{c.issuer_verification_status}</b></span>
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">Conf: <b>{c.confidence_score}%</b></span>
            </div>
            {c.admin_review && (
              <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
                <b>Admin review:</b> {c.admin_review.status.replaceAll('_', ' ')}
                {c.admin_review.comment && <p className="mt-1">{c.admin_review.comment}</p>}
                {c.admin_review.status === 'verified' && c.issuer_verification_status !== 'confirmed' && (
                  <p className="mt-1">Admin reviewed; independent issuer confirmation is still pending.</p>
                )}
              </div>
            )}
            {(c.missing_fields || []).length > 0 && (
              <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-2">
                Missing fields: {c.missing_fields.join(', ')}
              </p>
            )}
            {(c.flags || []).map((f, i) => (
              <p key={i} className="text-xs text-red-800 bg-red-50 border border-red-200 rounded-lg p-2">{f}</p>
            ))}
            <p className="text-[11px] font-mono text-slate-400 truncate">SHA-256: {c.file_sha256}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
