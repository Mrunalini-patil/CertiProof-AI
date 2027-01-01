import React, { useEffect, useState } from 'react';
import { Settings, Users, Save, FileBadge2, Download, RefreshCw } from 'lucide-react';
import { api, getToken } from '../lib/api';
import { PageHeader, StatCard } from '../components/UI';

export default function AdminPage() {
  const [data, setData] = useState(null);
  const [verificationRequests, setVerificationRequests] = useState([]);
  const [certificates, setCertificates] = useState([]);
  const [reviewNotes, setReviewNotes] = useState({});
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [overview, requests, certificateRecords] = await Promise.all([
      api('/api/admin/overview'),
      api('/api/admin/certificate-verification-requests'),
      api('/api/certificates'),
    ]);
    setData(overview);
    setVerificationRequests(requests);
    setCertificates(certificateRecords);
  };
  useEffect(() => { load().catch((error) => setMsg(error.message)); }, []);

  const savePolicy = async (key, num) => {
    await api(`/api/admin/policies/${key}`, { method: 'PUT', body: { value: { number: Number(num) } } });
    setMsg(`Policy '${key}' updated.`);
    load();
  };

  const decideCertificate = async (request, decision) => {
    const comment = (reviewNotes[request.id] || '').trim();
    if (!comment) {
      setMsg('Add a review note before recording a certificate decision.');
      return;
    }
    try {
      const result = await api(`/api/admin/certificate-verification-requests/${request.id}`, {
        method: 'PUT',
        body: { decision, comment },
      });
      setMsg(
        `Admin certificate review recorded as ${result.status}. ` +
        `Issuer verification remains ${result.issuer_verification_status} unless separately confirmed by the issuer.`,
      );
      setReviewNotes((previous) => {
        const next = { ...previous };
        delete next[request.id];
        return next;
      });
      await load();
    } catch (error) {
      setMsg(error.message);
    }
  };

  const reviewCertificate = async (certificate, decision) => {
    const noteKey = `certificate-${certificate.id}`;
    const comment = (reviewNotes[noteKey] || '').trim();
    if (!comment) {
      setMsg('Add a review note before recording a certificate decision.');
      return;
    }
    try {
      const result = await api(`/api/admin/certificates/${certificate.id}/review`, {
        method: 'PUT',
        body: { decision, comment },
      });
      setMsg(
        `Admin certificate review recorded as ${result.status}. ` +
        `Issuer verification remains ${result.issuer_verification_status} unless separately confirmed by the issuer.`,
      );
      setReviewNotes((previous) => {
        const next = { ...previous };
        delete next[noteKey];
        return next;
      });
      await load();
    } catch (error) {
      setMsg(error.message);
    }
  };

  const downloadCertificate = async (request) => {
    const certificate = request.certificate || request;
    try {
      const response = await fetch(certificate.file_url || `/api/certificates/${certificate.id}/file`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!response.ok) {
        let detail = `Certificate download failed (${response.status}).`;
        try {
          const body = await response.json();
          detail = body.detail || detail;
        } catch {
          // Keep the HTTP error when the response is not JSON.
        }
        throw new Error(detail);
      }
      const objectUrl = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = certificate.filename || 'certificate';
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    } catch (error) {
      setMsg(error.message);
    }
  };

  if (!data) {
    return msg
      ? <p className="text-sm text-red-700">{msg}</p>
      : <p className="text-sm text-slate-500">Loading admin console...</p>;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Admin & Verification Policy Console"
        subtitle="Manage demo users, inspect platform activity, review metrics, and tune verification decision thresholds."
        actions={
          <button onClick={() => load().catch((error) => setMsg(error.message))} className="btn-secondary text-xs">
            <RefreshCw className="w-4 h-4" /> Refresh review queue
          </button>
        }
      />
      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">{msg}</div>}

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Total Demo Users" value={data.users.length} icon={Users} accent="blue" />
        <StatCard label="Proof Cards Issued" value={data.metrics.total_proof_cards} accent="emerald" />
        <StatCard label="Pending Reviews" value={data.metrics.reviews_pending} accent="amber" />
        <StatCard label="Pending Certificate Requests" value={verificationRequests.filter((request) => request.status === 'pending').length} accent="amber" />
      </div>

      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Reviewer Requests: Verify Certificates</h2>
          <p className="text-sm text-slate-600">
            Inspect the uploaded certificate and OCR details, then record an admin review decision with a note.
            Admin review does not itself mean the issuer confirmed the certificate.
          </p>
        </div>
        {verificationRequests.map((request) => (
          <div key={request.id} className="card-surface p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="font-bold text-slate-900">{request.candidate_name} — {request.certificate.course_title || request.certificate.filename}</h3>
                <p className="text-xs text-slate-500">{request.candidate_email} • {request.certificate.issuer || 'Unknown issuer'} • Certificate ID: {request.certificate.certificate_id_code || 'Missing'}</p>
                <p className="text-xs text-slate-500 mt-1">Requested by {request.requested_by} • {new Date(request.created_at).toLocaleString()}</p>
              </div>
              <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${request.status === 'pending' ? 'bg-amber-50 text-amber-800' : 'bg-slate-100 text-slate-700'}`}>
                {request.status.replaceAll('_', ' ')}
              </span>
            </div>

            <div className="rounded-lg bg-blue-50 border border-blue-100 p-3 text-sm text-blue-900">
              <b>Reviewer message:</b> {request.request_message}
            </div>

            <div className="grid sm:grid-cols-2 gap-3 text-sm">
              <p>Candidate on certificate: <b>{request.certificate.candidate_name || 'Missing'}</b></p>
              <p>Issue date: <b>{request.certificate.issue_date || 'Missing'}</b></p>
              <p>Automated certificate status: <b>{request.certificate.status}</b></p>
              <p>Issuer check: <b>{request.certificate.issuer_verification_status}</b></p>
            </div>

            <div className="flex flex-wrap gap-2">
              <button onClick={() => downloadCertificate(request)} className="btn-secondary text-xs">
                <Download className="w-4 h-4" /> Download Original Certificate
              </button>
              <a href={`/certificates`} className="btn-secondary text-xs">
                <FileBadge2 className="w-4 h-4" /> Certificate Records
              </a>
            </div>

            {(request.certificate.flags || []).length > 0 && (
              <div className="space-y-1">
                {request.certificate.flags.map((flag, index) => (
                  <p key={index} className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">{flag}</p>
                ))}
              </div>
            )}
            <details className="text-xs">
              <summary className="cursor-pointer font-semibold text-slate-700">View extracted certificate text</summary>
              <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded bg-slate-50 p-3 text-slate-600">{request.certificate.extracted_text || 'No text could be extracted.'}</pre>
            </details>

            {request.admin_comment && (
              <p className="text-sm text-slate-700"><b>Admin decision note:</b> {request.admin_comment}</p>
            )}
            {request.status === 'pending' && (
              <div className="space-y-2 border-t border-slate-200 pt-3">
                <textarea
                  className="input-field h-20"
                  placeholder="Explain what you checked and why this decision was reached..."
                  value={reviewNotes[request.id] || ''}
                  onChange={(event) => setReviewNotes((previous) => ({ ...previous, [request.id]: event.target.value }))}
                />
                <div className="flex flex-wrap gap-2">
                  <button onClick={() => decideCertificate(request, 'verified')} className="btn-primary text-xs">Verify Certificate</button>
                  <button onClick={() => decideCertificate(request, 'rejected')} className="btn-secondary text-xs">Reject Certificate</button>
                  <button onClick={() => decideCertificate(request, 'needs_more_info')} className="btn-secondary text-xs">Request More Information</button>
                </div>
              </div>
            )}
          </div>
        ))}
        {verificationRequests.length === 0 && (
          <div className="card-surface p-6 text-sm text-slate-500">No certificate verification requests from reviewers.</div>
        )}
      </section>

      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900">All Candidate Certificates</h2>
          <p className="text-sm text-slate-600">
            Admins can inspect every uploaded certificate and record a verification decision, even before a reviewer sends a request.
          </p>
        </div>
        <div className="grid lg:grid-cols-2 gap-4">
          {certificates.map((certificate) => {
            const candidateName = data.users.find((candidate) => candidate.id === certificate.user_id)?.full_name || certificate.candidate_name || 'Unknown candidate';
            const noteKey = `certificate-${certificate.id}`;
            return (
              <div key={certificate.id} className="card-surface p-5 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-slate-900">{candidateName} — {certificate.course_title || certificate.filename}</h3>
                    <p className="text-xs text-slate-500">{certificate.issuer || 'Unknown issuer'} • ID: {certificate.certificate_id_code || 'Missing'} • Issue date: {certificate.issue_date || 'Missing'}</p>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{certificate.status.replaceAll('_', ' ')}</span>
                </div>
                <p className="text-xs text-slate-600">Issuer check: <b>{certificate.issuer_verification_status}</b> • Confidence: <b>{certificate.confidence_score}%</b></p>
                <button onClick={() => downloadCertificate(certificate)} className="btn-secondary text-xs">
                  <Download className="w-4 h-4" /> Download Original Certificate
                </button>
                <details className="text-xs">
                  <summary className="cursor-pointer font-semibold text-slate-700">View extracted text and flags</summary>
                  <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap rounded bg-slate-50 p-3 text-slate-600">{certificate.extracted_text || 'No text could be extracted.'}</pre>
                  {(certificate.flags || []).map((flag, index) => (
                    <p key={index} className="mt-1 rounded bg-amber-50 p-2 text-amber-800">{flag}</p>
                  ))}
                </details>
                {certificate.status === 'NEEDS_HUMAN_REVIEW' && (
                  <div className="space-y-2 border-t border-slate-200 pt-3">
                    <textarea
                      className="input-field h-16"
                      placeholder="Record what you checked before deciding..."
                      value={reviewNotes[noteKey] || ''}
                      onChange={(event) => setReviewNotes((previous) => ({ ...previous, [noteKey]: event.target.value }))}
                    />
                    <div className="flex flex-wrap gap-2">
                      <button onClick={() => reviewCertificate(certificate, 'verified')} className="btn-primary text-xs">Mark Verified</button>
                      <button onClick={() => reviewCertificate(certificate, 'rejected')} className="btn-secondary text-xs">Reject</button>
                      <button onClick={() => reviewCertificate(certificate, 'needs_more_info')} className="btn-secondary text-xs">Need More Information</button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
        {certificates.length === 0 && (
          <div className="card-surface p-6 text-sm text-slate-500">No candidate certificates have been uploaded.</div>
        )}
      </section>

      <div className="card-surface p-6 space-y-4">
        <h2 className="font-bold text-slate-900 flex items-center gap-2"><Settings className="w-4 h-4 text-blue-600" /> Verification Policies</h2>
        <div className="grid md:grid-cols-2 gap-4">
          {data.policies.map((p) => (
            <div key={p.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
              <p className="font-bold text-sm text-slate-900">{p.label}</p>
              <p className="text-xs text-slate-600">{p.description}</p>
              {'number' in (p.value || {}) && (
                <div className="flex gap-2 items-center">
                  <input
                    type="number"
                    defaultValue={p.value.number}
                    id={`pol-${p.key}`}
                    className="input-field w-28 text-xs"
                  />
                  <button
                    onClick={() => savePolicy(p.key, document.getElementById(`pol-${p.key}`).value)}
                    className="btn-primary text-xs py-1.5"
                  >
                    <Save className="w-3.5 h-3.5" /> Save
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="card-surface overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200">
          <h2 className="font-bold text-slate-900">Seeded Demo Users</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 font-semibold">
              <tr>
                <th className="text-left px-6 py-3">Name</th>
                <th className="text-left px-4 py-3">Email</th>
                <th className="text-left px-4 py-3">Role</th>
                <th className="text-left px-6 py-3">Persona</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.users.map((u) => (
                <tr key={u.id}>
                  <td className="px-6 py-2.5 font-semibold">{u.full_name}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{u.email}</td>
                  <td className="px-4 py-2.5 uppercase text-xs font-bold text-blue-700">{u.role}</td>
                  <td className="px-6 py-2.5 text-xs text-slate-500">{u.persona_tag}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
