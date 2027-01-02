import copy
import sys
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from synthetic_evidence_generator import SCENARIOS, generate_scenario

from .adapters.bhashini_adapter import bhashini_adapter
from .adapters.llm_adapter import llm_adapter
from .adapters.ocr_adapter import ocr_adapter
from .adapters.rings_adapter import rings_adapter
from .agents.certificate_agent import certificate_agent
from .agents.decision_engine import decision_engine
from .config import settings
from .database import SessionLocal, get_db, init_db
from .models import (
    AccessRequest,
    AgentRunLog,
    AuthToken,
    Certificate,
    CertificateVerificationRequest,
    ConsentAuditLog,
    ConsentSetting,
    DisclosureAuditLog,
    EmployerShare,
    EvidenceRecord,
    IssuerEscalation,
    PrivacyPreference,
    ProofCard,
    ReviewCase,
    SyntheticLabRun,
    User,
    VerificationDecision,
    VerificationMetricEvent,
    VerificationPolicy,
)
from .security import (
    create_access_token,
    generate_proof_card_pdf,
    generate_qr_png_bytes,
    hash_token,
    key_manager,
    sha256_bytes,
    verify_password,
)
from .seed import seed_database
from .services import (
    build_proof_card_for_user,
    compute_synthetic_evaluation_metrics,
    get_policy_dict,
    log_consent_action,
    process_raw_sessions_for_user,
    reissue_proof_card_after_review,
    run_autonomous_agent_for_user,
    serialize_card_view,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, force_reset=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title="CertiProof AI API",
    description="Autonomous consent-based Proof-of-Work verification platform for INCURSION 2027",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    raw = authorization.split(" ", 1)[1].strip()
    th = hash_token(raw)
    tok = db.query(AuthToken).filter(AuthToken.token_hash == th).first()
    if not tok:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    exp = tok.expires_at if tok.expires_at.tzinfo else tok.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        db.delete(tok)
        db.commit()
        raise HTTPException(status_code=401, detail="Token expired.")
    user = db.query(User).filter(User.id == tok.user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return user


def require_roles(*roles: str):
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail=f"Requires role: {', '.join(roles)}")
        return user
    return _dep


def user_summary(u: User) -> Dict[str, Any]:
    return {
        "id": u.id,
        "email": u.email,
        "full_name": u.full_name,
        "role": u.role,
        "college": u.college,
        "organization": u.organization,
        "headline": u.headline,
        "bio": u.bio,
        "persona_tag": u.persona_tag,
    }


def serialize_evidence(r: EvidenceRecord) -> Dict[str, Any]:
    return {
        "id": r.id,
        "user_id": r.user_id,
        "source": r.source,
        "source_provenance": r.source_provenance,
        "is_synthetic": r.is_synthetic,
        "session_id": r.session_id,
        "title": r.title,
        "summary": r.summary,
        "activity_type": r.activity_type,
        "skills": r.skills or [],
        "project_name": r.project_name,
        "duration_minutes": r.duration_minutes,
        "started_at": r.started_at.isoformat() if r.started_at else "",
        "ended_at": r.ended_at.isoformat() if r.ended_at else "",
        "status": r.status,
        "confidence_score": r.confidence_score,
        "extracted_data": r.extracted_data or {},
        "validation_result": r.validation_result or {},
        "fraud_result": r.fraud_result or {},
        "raw_payload": r.raw_payload or {},
        "ground_truth_label": r.ground_truth_label,
        "created_at": r.created_at.isoformat() if r.created_at else "",
    }


def serialize_certificate(c: Certificate) -> Dict[str, Any]:
    return {
        "id": c.id,
        "user_id": c.user_id,
        "filename": c.filename,
        "content_type": c.content_type,
        "file_sha256": c.file_sha256,
        "extracted_text": c.extracted_text,
        "issuer": c.issuer,
        "candidate_name": c.candidate_name,
        "certificate_id_code": c.certificate_id_code,
        "issue_date": c.issue_date,
        "course_title": c.course_title,
        "missing_fields": c.missing_fields or [],
        "flags": c.flags or [],
        "is_duplicate": c.is_duplicate,
        "status": c.status,
        "confidence_score": c.confidence_score,
        "issuer_verification_status": c.issuer_verification_status,
        "verification_url": c.verification_url,
        "agent_report": c.agent_report or {},
        "created_at": c.created_at.isoformat() if c.created_at else "",
    }


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str
    password: str


class ConsentUpdateRequest(BaseModel):
    rings_enabled: Optional[bool] = None
    browser_enabled: Optional[bool] = None
    ide_enabled: Optional[bool] = None
    git_enabled: Optional[bool] = None
    ai_validation_enabled: Optional[bool] = None
    recruiter_sharing_enabled: Optional[bool] = None
    discoverable_by_skill: Optional[bool] = None
    collection_state: Optional[str] = None
    rings_connected: Optional[bool] = None


class PrivacyUpdateRequest(BaseModel):
    show_name: Optional[bool] = None
    show_college: Optional[bool] = None
    show_email: Optional[bool] = None
    show_photo: Optional[bool] = None
    show_skills: Optional[bool] = None
    show_learning_history: Optional[bool] = None
    show_project_summaries: Optional[bool] = None
    show_duration: Optional[bool] = None
    show_certificates: Optional[bool] = None


class GenerateCardRequest(BaseModel):
    title: str = "Proof-of-Work Evidence Card"
    evidence_ids: Optional[List[int]] = None


class ShareCreateRequest(BaseModel):
    proof_card_id: int
    employer_name: str
    employer_email: str = ""
    reveal_name: bool = False
    reveal_college: bool = False
    reveal_email: bool = False
    reveal_skills: bool = True
    reveal_learning_history: bool = True
    reveal_project_summaries: bool = True
    reveal_duration: bool = False
    reveal_certificates: bool = True
    expires_days: int = Field(default=30, ge=1, le=365)


class ShareUpdateRequest(BaseModel):
    reveal_name: Optional[bool] = None
    reveal_college: Optional[bool] = None
    reveal_email: Optional[bool] = None
    reveal_skills: Optional[bool] = None
    reveal_learning_history: Optional[bool] = None
    reveal_project_summaries: Optional[bool] = None
    reveal_duration: Optional[bool] = None
    reveal_certificates: Optional[bool] = None
    revoked: Optional[bool] = None


class ReviewActionRequest(BaseModel):
    decision: str  # approved, rejected, more_evidence_requested
    comment: str = ""


class AdminVerificationRequestCreate(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AdminVerificationDecisionRequest(BaseModel):
    decision: str
    comment: str = Field(min_length=1, max_length=2000)


class ReviewerEvidenceStatusRequest(BaseModel):
    status: str
    comment: str = ""


class EscalationConsentRequest(BaseModel):
    consented: bool
    note: str = ""


class EscalationResponseRequest(BaseModel):
    status: str  # confirmed, rejected, unanswered
    issuer_response: str = ""
    share_with_recruiters: bool = False


class AccessRequestCreate(BaseModel):
    proof_id: str
    employer_name: str
    employer_email: str = ""
    requested_fields: List[str] = ["name", "email"]
    reason: str = ""


class TamperVerifyRequest(BaseModel):
    proof_id: str
    payload: Dict[str, Any]
    expected_sha256: Optional[str] = None
    signature_b64: Optional[str] = None


class LocalIngestionRequest(BaseModel):
    sessions: List[Dict[str, Any]]


class PolicyUpdateRequest(BaseModel):
    value: Dict[str, Any]


# ---------------------------------------------------------------------------
# Health & System status
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "key_id": key_manager.key_id,
        "public_key_fingerprint": key_manager.public_key_fingerprint(),
        "rings": rings_adapter.status(),
        "llm": llm_adapter.status(),
        "bhashini": bhashini_adapter.status(),
        "ocr": ocr_adapter.status(),
    }


@app.get("/api/crypto/public-key")
def get_public_key():
    return {
        "key_id": key_manager.key_id,
        "algorithm": "Ed25519",
        "hash_algorithm": "SHA-256",
        "fingerprint": key_manager.public_key_fingerprint(),
        "status": "ACTIVE",
        "public_key_pem": key_manager.public_key_pem(),
    }


# ---------------------------------------------------------------------------
# Auth & Demo accounts
# ---------------------------------------------------------------------------

@app.get("/api/auth/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.id.asc()).all()
    return [user_summary(u) for u in users]


@app.post("/api/auth/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.strip().lower()).first()
    if not user or not verify_password(body.password, user.password_hash, user.password_salt):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    raw, th, exp = create_access_token()
    db.add(AuthToken(token_hash=th, user_id=user.id, expires_at=exp))
    db.commit()
    return {"access_token": raw, "token_type": "bearer", "expires_at": exp.isoformat(), "user": user_summary(user)}


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(default=None), db: Session = Depends(get_db)):
    if authorization and authorization.startswith("Bearer "):
        th = hash_token(authorization.split(" ", 1)[1].strip())
        tok = db.query(AuthToken).filter(AuthToken.token_hash == th).first()
        if tok:
            db.delete(tok)
            db.commit()
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return user_summary(user)


# ---------------------------------------------------------------------------
# Rings Adapter & Consent Controls
# ---------------------------------------------------------------------------

@app.get("/api/rings/status")
def get_rings_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    consent = db.query(ConsentSetting).filter(ConsentSetting.user_id == user.id).first()
    st = rings_adapter.status()
    st["user_connected"] = bool(consent.rings_connected) if consent else False
    st["collection_state"] = consent.collection_state if consent else "paused"
    st["rings_enabled"] = bool(consent.rings_enabled) if consent else False
    return st


@app.get("/api/rings/connections")
def list_candidate_rings_connections(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    candidates = db.query(User).filter(User.role == "candidate").order_by(User.full_name.asc()).all()
    candidate_ids = [candidate.id for candidate in candidates]
    if not candidate_ids:
        return []

    consents = {
        consent.user_id: consent
        for consent in db.query(ConsentSetting).filter(ConsentSetting.user_id.in_(candidate_ids)).all()
    }
    session_counts = dict(
        db.query(EvidenceRecord.user_id, func.count(EvidenceRecord.id))
        .filter(EvidenceRecord.user_id.in_(candidate_ids))
        .group_by(EvidenceRecord.user_id)
        .all()
    )
    live_connected = bool(rings_adapter.status().get("live_connected", False))
    return [
        {
            "candidate_id": candidate.id,
            "candidate_name": candidate.full_name,
            "candidate_email": candidate.email,
            "connection_status": "configured" if consents.get(candidate.id) and consents[candidate.id].rings_connected else "not_connected",
            "mode": consents[candidate.id].rings_mode if candidate.id in consents else "disconnected",
            "collection_state": consents[candidate.id].collection_state if candidate.id in consents else "paused",
            "source_permissions": {
                "rings": bool(consents[candidate.id].rings_enabled) if candidate.id in consents else False,
                "browser": bool(consents[candidate.id].browser_enabled) if candidate.id in consents else False,
                "ide": bool(consents[candidate.id].ide_enabled) if candidate.id in consents else False,
                "git": bool(consents[candidate.id].git_enabled) if candidate.id in consents else False,
            },
            "sessions_recorded": session_counts.get(candidate.id, 0),
            "live_connected": live_connected,
        }
        for candidate in candidates
    ]


@app.post("/api/rings/ingest-local")
def ingest_local_rings_json(
    body: LocalIngestionRequest,
    user: User = Depends(require_roles("candidate", "admin")),
    db: Session = Depends(get_db),
):
    if not body.sessions:
        raise HTTPException(status_code=400, detail="Provide at least one session JSON object.")
    normalized = []
    for s in body.sessions:
        item = dict(s)
        item["source"] = "LOCAL_EXPORT"
        item["source_provenance"] = "User-Uploaded Local Rings-Format JSON Export"
        item["is_synthetic"] = bool(s.get("is_synthetic", False))
        normalized.append(item)
    run_log = process_raw_sessions_for_user(db, user, normalized, trigger="local_json_upload", source_label="LOCAL_EXPORT")
    return {
        "run_id": run_log.id,
        "collected": run_log.records_collected,
        "processed": run_log.records_processed,
        "duplicates_skipped": run_log.duplicates_skipped,
        "summary": run_log.summary,
        "processing_ms": run_log.processing_ms,
    }


@app.get("/api/consent")
def get_consent(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(ConsentSetting).filter(ConsentSetting.user_id == user.id).first()
    audits = (
        db.query(ConsentAuditLog)
        .filter(ConsentAuditLog.user_id == user.id)
        .order_by(ConsentAuditLog.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "settings": {
            "rings_enabled": c.rings_enabled,
            "browser_enabled": c.browser_enabled,
            "ide_enabled": c.ide_enabled,
            "git_enabled": c.git_enabled,
            "ai_validation_enabled": c.ai_validation_enabled,
            "recruiter_sharing_enabled": c.recruiter_sharing_enabled,
            "discoverable_by_skill": c.discoverable_by_skill,
            "collection_state": c.collection_state,
            "rings_connected": c.rings_connected,
            "rings_mode": c.rings_mode,
            "updated_at": c.updated_at.isoformat() if c.updated_at else "",
        },
        "audit_logs": [
            {"id": a.id, "action": a.action, "details": a.details, "created_at": a.created_at.isoformat()}
            for a in audits
        ],
    }


@app.put("/api/consent")
def update_consent(body: ConsentUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(ConsentSetting).filter(ConsentSetting.user_id == user.id).first()
    changes = {}
    for field, val in body.model_dump(exclude_none=True).items():
        if field == "collection_state" and val not in ("active", "paused", "revoked"):
            raise HTTPException(status_code=400, detail="collection_state must be active, paused, or revoked")
        setattr(c, field, val)
        changes[field] = val
    if changes.get("collection_state") == "revoked":
        c.rings_enabled = False
        c.browser_enabled = False
        c.ide_enabled = False
        c.git_enabled = False
        c.ai_validation_enabled = False
        c.rings_connected = False
    log_consent_action(db, user.id, user.id, "CONSENT_UPDATED", changes)
    db.commit()
    db.refresh(c)
    return {"ok": True, "changes": changes, "collection_state": c.collection_state}


# ---------------------------------------------------------------------------
# Autonomous Agent & Evidence
# ---------------------------------------------------------------------------

@app.post("/api/agent/run")
def trigger_agent(user: User = Depends(require_roles("candidate", "admin")), db: Session = Depends(get_db)):
    try:
        run_log = run_autonomous_agent_for_user(db, user, trigger="manual_dashboard")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "id": run_log.id,
        "status": run_log.status,
        "source": run_log.source,
        "records_collected": run_log.records_collected,
        "records_processed": run_log.records_processed,
        "duplicates_skipped": run_log.duplicates_skipped,
        "processing_ms": run_log.processing_ms,
        "summary": run_log.summary,
        "created_at": run_log.created_at.isoformat(),
    }


@app.get("/api/agent/runs")
def list_agent_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AgentRunLog)
    if user.role == "candidate":
        q = q.filter(AgentRunLog.user_id == user.id)
    rows = q.order_by(AgentRunLog.created_at.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "trigger": r.trigger,
            "source": r.source,
            "status": r.status,
            "records_collected": r.records_collected,
            "records_processed": r.records_processed,
            "duplicates_skipped": r.duplicates_skipped,
            "processing_ms": r.processing_ms,
            "summary": r.summary,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@app.get("/api/evidence")
def list_evidence(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(EvidenceRecord)
    if user.role == "candidate":
        q = q.filter(EvidenceRecord.user_id == user.id)
    elif user.role == "recruiter":
        raise HTTPException(status_code=403, detail="Recruiters may only view shared Proof Cards.")
    rows = q.order_by(EvidenceRecord.started_at.desc()).all()
    return [serialize_evidence(r) for r in rows]


@app.get("/api/verification/decisions")
def list_decisions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(VerificationDecision)
    if user.role == "candidate":
        q = q.filter(VerificationDecision.user_id == user.id)
    elif user.role == "recruiter":
        raise HTTPException(status_code=403, detail="Recruiters may only view shared Proof Cards.")
    rows = q.order_by(VerificationDecision.created_at.desc()).limit(60).all()
    return [
        {
            "id": d.id,
            "evidence_id": d.evidence_id,
            "user_id": d.user_id,
            "status": d.status,
            "confidence_score": d.confidence_score,
            "explanation": d.explanation,
            "agent_results": d.agent_results,
            "evidence_refs": d.evidence_refs,
            "decided_by": d.decided_by,
            "created_at": d.created_at.isoformat(),
        }
        for d in rows
    ]


@app.post("/api/evidence/{evidence_id}/request-review")
def request_human_review(evidence_id: int, user: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    rec = db.query(EvidenceRecord).filter(EvidenceRecord.id == evidence_id, EvidenceRecord.user_id == user.id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Evidence record not found.")
    existing = db.query(ReviewCase).filter(ReviewCase.evidence_id == rec.id, ReviewCase.status == "pending").first()
    if existing:
        return {"ok": True, "case_id": existing.id, "message": "Human review already pending."}
    case = ReviewCase(
        user_id=user.id,
        evidence_id=rec.id,
        case_type="evidence_review",
        status="pending",
        priority="medium",
        risk_score=float((rec.fraud_result or {}).get("risk_score", 0)),
        reason="Candidate manually requested independent human review.",
        agent_findings={"validation": rec.validation_result, "fraud": rec.fraud_result},
    )
    rec.status = "NEEDS_HUMAN_REVIEW"
    db.add(case)
    db.commit()
    return {"ok": True, "case_id": case.id}


# ---------------------------------------------------------------------------
# Certificates & Issuer Escalation
# ---------------------------------------------------------------------------

@app.get("/api/certificates")
def list_certificates(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Certificate)
    if user.role == "candidate":
        q = q.filter(Certificate.user_id == user.id)
    rows = q.order_by(Certificate.created_at.desc()).all()
    certificate_ids = [certificate.id for certificate in rows]
    requests = db.query(CertificateVerificationRequest).filter(
        CertificateVerificationRequest.certificate_id.in_(certificate_ids or [-1])
    ).order_by(CertificateVerificationRequest.created_at.desc()).all()
    latest_request_by_certificate = {}
    for request in requests:
        latest_request_by_certificate.setdefault(request.certificate_id, request)
    result = []
    for certificate in rows:
        data = serialize_certificate(certificate)
        if user.role == "admin":
            data["extracted_text"] = certificate.extracted_text
            data["file_url"] = f"/api/certificates/{certificate.id}/file"
        request = latest_request_by_certificate.get(certificate.id)
        if request:
            data["admin_review"] = {
                "status": request.status,
                "comment": request.admin_comment,
                "decided_at": request.decided_at.isoformat() if request.decided_at else None,
            }
        result.append(data)
    return result


@app.get("/api/certificates/{certificate_id}/file")
def get_certificate_file(
    certificate_id: int,
    user: User = Depends(require_roles("candidate", "reviewer", "admin")),
    db: Session = Depends(get_db),
):
    query = db.query(Certificate).filter(Certificate.id == certificate_id)
    if user.role == "candidate":
        query = query.filter(Certificate.user_id == user.id)
    certificate = query.first()
    if not certificate or not certificate.stored_path:
        raise HTTPException(status_code=404, detail="Certificate file not found.")

    uploads_dir = Path(settings.uploads_dir).resolve()
    file_path = Path(certificate.stored_path).resolve()
    if uploads_dir not in file_path.parents or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Certificate file not found.")
    return FileResponse(
        path=file_path,
        media_type=certificate.content_type,
        filename=certificate.filename,
    )


@app.post("/api/certificates/upload")
async def upload_certificate(
    file: UploadFile = File(...),
    issuer: str = Form(default=""),
    candidate_name: str = Form(default=""),
    certificate_id_code: str = Form(default=""),
    issue_date: str = Form(default=""),
    course_title: str = Form(default=""),
    user: User = Depends(require_roles("candidate", "admin")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 8 MB).")

    file_hash = sha256_bytes(content)
    safe_name = f"{uuid.uuid4().hex[:8]}_{Path(file.filename or 'cert.pdf').name}"
    dest = Path(settings.uploads_dir) / safe_name
    dest.write_bytes(content)

    ocr = ocr_adapter.extract(content, file.filename or "", file.content_type or "")
    parsed = ocr["parsed_fields"]

    final_issuer = issuer.strip() or parsed["issuer"]
    final_cand = candidate_name.strip() or parsed["candidate_name"]
    final_code = certificate_id_code.strip() or parsed["certificate_id_code"]
    final_date = issue_date.strip() or parsed["issue_date"]
    final_course = course_title.strip() or parsed["course_title"]

    dup = False
    if final_code:
        if db.query(Certificate).filter(Certificate.certificate_id_code == final_code).first():
            dup = True
    if not dup and db.query(Certificate).filter(Certificate.file_sha256 == file_hash).first():
        dup = True

    report = certificate_agent.run(
        issuer=final_issuer,
        candidate_name=final_cand,
        certificate_id_code=final_code,
        issue_date=final_date,
        course_title=final_course,
        extracted_text=ocr["extracted_text"],
        metadata=ocr["metadata"],
        is_duplicate=dup,
        expected_candidate_name=user.full_name,
    )

    cert = Certificate(
        user_id=user.id,
        filename=file.filename or safe_name,
        stored_path=str(dest),
        content_type=file.content_type or "application/pdf",
        file_sha256=file_hash,
        extracted_text=ocr["extracted_text"],
        issuer=final_issuer,
        candidate_name=final_cand,
        certificate_id_code=final_code,
        issue_date=final_date,
        course_title=final_course,
        missing_fields=report["missing_fields"],
        flags=report["flags"],
        is_duplicate=dup,
        status=report["status"],
        confidence_score=report["confidence_score"],
        issuer_verification_status="unverified",
        verification_url=report["verification_url"],
        agent_report={**report, "ocr_method": ocr["method"], "metadata": ocr["metadata"]},
    )
    db.add(cert)
    db.flush()

    db.add(ReviewCase(
        user_id=user.id,
        certificate_id=cert.id,
        case_type="certificate_review",
        status="pending",
        priority="high" if dup else "medium",
        risk_score=75.0 if dup else 35.0,
        reason=report["recommendation"],
        agent_findings=report,
    ))
    db.add(IssuerEscalation(
        certificate_id=cert.id,
        user_id=user.id,
        issuer_name=final_issuer or "Unknown Issuer",
        candidate_consented=False,
        status="awaiting_consent",
        request_note="Escalation available pending explicit candidate permission.",
    ))
    db.commit()
    db.refresh(cert)
    return serialize_certificate(cert)


@app.get("/api/escalations")
def list_escalations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(IssuerEscalation)
    if user.role == "candidate":
        q = q.filter(IssuerEscalation.user_id == user.id)
    rows = q.order_by(IssuerEscalation.created_at.desc()).all()
    out = []
    for e in rows:
        cert = db.query(Certificate).filter(Certificate.id == e.certificate_id).first()
        cand = db.query(User).filter(User.id == e.user_id).first()
        out.append({
            "id": e.id,
            "certificate_id": e.certificate_id,
            "certificate": serialize_certificate(cert) if cert else None,
            "candidate_name": cand.full_name if cand else "Unknown",
            "issuer_name": e.issuer_name,
            "candidate_consented": e.candidate_consented,
            "consent_timestamp": e.consent_timestamp.isoformat() if e.consent_timestamp else None,
            "status": e.status,
            "request_note": e.request_note,
            "issuer_response": e.issuer_response,
            "share_with_recruiters": e.share_with_recruiters,
            "created_at": e.created_at.isoformat(),
            "updated_at": e.updated_at.isoformat() if e.updated_at else "",
        })
    return out


@app.post("/api/escalations/{esc_id}/consent")
def consent_escalation(esc_id: int, body: EscalationConsentRequest, user: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    e = db.query(IssuerEscalation).filter(IssuerEscalation.id == esc_id, IssuerEscalation.user_id == user.id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Escalation request not found.")
    e.candidate_consented = body.consented
    e.consent_timestamp = datetime.now(timezone.utc) if body.consented else None
    e.status = "pending_issuer" if body.consented else "awaiting_consent"
    if body.note:
        e.request_note = body.note
    cert = db.query(Certificate).filter(Certificate.id == e.certificate_id).first()
    if cert:
        cert.issuer_verification_status = "escalated" if body.consented else "unverified"
    log_consent_action(db, user.id, user.id, "ISSUER_ESCALATION_CONSENT", {"escalation_id": esc_id, "consented": body.consented, "issuer": e.issuer_name})
    db.commit()
    return {"ok": True, "status": e.status, "candidate_consented": e.candidate_consented}


@app.post("/api/escalations/{esc_id}/record-response")
def record_issuer_response(esc_id: int, body: EscalationResponseRequest, user: User = Depends(require_roles("reviewer", "admin")), db: Session = Depends(get_db)):
    e = db.query(IssuerEscalation).filter(IssuerEscalation.id == esc_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Escalation not found.")
    if not e.candidate_consented:
        raise HTTPException(status_code=403, detail="Cannot contact or log response without explicit candidate consent.")
    if body.status not in ("confirmed", "rejected", "unanswered"):
        raise HTTPException(status_code=400, detail="Status must be confirmed, rejected, or unanswered.")
    e.status = body.status
    e.issuer_response = body.issuer_response
    e.share_with_recruiters = body.share_with_recruiters
    e.reviewer_id = user.id

    cert = db.query(Certificate).filter(Certificate.id == e.certificate_id).first()
    if cert:
        cert.issuer_verification_status = body.status
        if body.status == "confirmed":
            cert.status = "VERIFIED"
            cert.confidence_score = 94.0
        elif body.status == "rejected":
            cert.status = "REJECTED"
            cert.confidence_score = 10.0
        else:
            cert.status = "NEEDS_HUMAN_REVIEW"
    db.commit()
    return {"ok": True, "status": e.status, "note": "Issuer response recorded locally for demo audit trail."}


# ---------------------------------------------------------------------------
# Human Reviewer Portal
# ---------------------------------------------------------------------------

@app.get("/api/reviews")
def list_reviews(user: User = Depends(require_roles("reviewer", "admin")), db: Session = Depends(get_db)):
    cases = db.query(ReviewCase).order_by(ReviewCase.created_at.desc()).all()
    out = []
    for c in cases:
        cand = db.query(User).filter(User.id == c.user_id).first()
        ev = db.query(EvidenceRecord).filter(EvidenceRecord.id == c.evidence_id).first() if c.evidence_id else None
        cert = db.query(Certificate).filter(Certificate.id == c.certificate_id).first() if c.certificate_id else None
        admin_request = db.query(CertificateVerificationRequest).filter(
            CertificateVerificationRequest.review_case_id == c.id
        ).order_by(CertificateVerificationRequest.created_at.desc()).first() if c.certificate_id else None
        out.append({
            "id": c.id,
            "user_id": c.user_id,
            "candidate_name": cand.full_name if cand else "Unknown",
            "candidate_email": cand.email if cand else "",
            "candidate_persona_tag": cand.persona_tag if cand else "",
            "case_type": c.case_type,
            "status": c.status,
            "priority": c.priority,
            "risk_score": c.risk_score,
            "reason": c.reason,
            "agent_findings": c.agent_findings,
            "reviewer_comment": c.reviewer_comment,
            "admin_verification_request": {
                "status": admin_request.status,
                "message": admin_request.request_message,
                "admin_comment": admin_request.admin_comment,
            } if admin_request else None,
            "evidence": serialize_evidence(ev) if ev else None,
            "certificate": serialize_certificate(cert) if cert else None,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat() if c.updated_at else "",
        })
    return out


@app.get("/api/reviewer/candidates")
def list_reviewer_candidates(
    user: User = Depends(require_roles("reviewer", "admin")),
    db: Session = Depends(get_db),
):
    candidates = db.query(User).filter(User.role == "candidate").order_by(User.full_name).all()
    candidate_ids = [candidate.id for candidate in candidates]
    if not candidate_ids:
        return []

    evidence_by_user = {candidate_id: [] for candidate_id in candidate_ids}
    for record in db.query(EvidenceRecord).filter(
        EvidenceRecord.user_id.in_(candidate_ids)
    ).order_by(EvidenceRecord.started_at.desc()).all():
        evidence_by_user[record.user_id].append(record)

    cards_by_user = {candidate_id: [] for candidate_id in candidate_ids}
    for card in db.query(ProofCard).filter(ProofCard.user_id.in_(candidate_ids)).order_by(
        ProofCard.issued_at.desc()
    ).all():
        cards_by_user[card.user_id].append(card)

    overview = []
    for candidate in candidates:
        records = evidence_by_user[candidate.id]
        status_counts = {}
        for record in records:
            status_counts[record.status] = status_counts.get(record.status, 0) + 1

        overview.append({
            "id": candidate.id,
            "full_name": candidate.full_name,
            "email": candidate.email,
            "evidence_status_counts": status_counts,
            "evidence": [
                {
                    "id": record.id,
                    "title": record.title,
                    "session_id": record.session_id,
                    "status": record.status,
                    "confidence_score": record.confidence_score,
                    "risk_score": (record.fraud_result or {}).get("risk_score", 0),
                }
                for record in records
            ],
            "cards": [
                {
                    "proof_id": card.proof_id,
                    "title": card.title,
                    "card_status": card.status.upper(),
                    "verification_status": card.verification_status,
                    "evidence_status_summary": (card.canonical_payload or {}).get("evidence_status_summary", {}),
                    "integrity_result": key_manager.verify_payload(
                        card.canonical_payload or {},
                        card.sha256_hash,
                        card.signature_b64,
                    )["result"],
                }
                for card in cards_by_user[candidate.id]
            ],
        })
    return overview


@app.post("/api/reviews/{case_id}/request-admin-verification")
def request_admin_verification(
    case_id: int,
    body: AdminVerificationRequestCreate,
    user: User = Depends(require_roles("reviewer")),
    db: Session = Depends(get_db),
):
    case = db.query(ReviewCase).filter(ReviewCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Review case not found.")
    if case.case_type != "certificate_review" or not case.certificate_id:
        raise HTTPException(status_code=400, detail="Admin verification requests are only for certificate review cases.")
    if case.status != "pending":
        raise HTTPException(status_code=409, detail="This certificate review case is no longer pending.")
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="A message for the admin is required.")

    existing_request = db.query(CertificateVerificationRequest).filter(
        CertificateVerificationRequest.review_case_id == case.id,
        CertificateVerificationRequest.status == "pending",
    ).first()
    if existing_request:
        verification_request = existing_request
        verification_request.request_message = message
        verification_request.requested_by = user.id
    else:
        verification_request = CertificateVerificationRequest(
            review_case_id=case.id,
            certificate_id=case.certificate_id,
            candidate_id=case.user_id,
            requested_by=user.id,
            request_message=message,
        )
        db.add(verification_request)
    case.reviewer_id = user.id
    case.reviewer_comment = f"Requested admin certificate verification: {message}"
    db.commit()
    db.refresh(verification_request)
    return {
        "ok": True,
        "request_id": verification_request.id,
        "status": verification_request.status,
        "message": verification_request.request_message,
    }


@app.get("/api/admin/certificate-verification-requests")
def list_admin_certificate_verification_requests(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    requests = db.query(CertificateVerificationRequest).order_by(
        CertificateVerificationRequest.created_at.desc()
    ).limit(100).all()
    result = []
    for verification_request in requests:
        certificate = db.query(Certificate).filter(
            Certificate.id == verification_request.certificate_id
        ).first()
        candidate = db.query(User).filter(User.id == verification_request.candidate_id).first()
        requester = db.query(User).filter(User.id == verification_request.requested_by).first()
        if not certificate or not candidate:
            continue
        result.append({
            "id": verification_request.id,
            "review_case_id": verification_request.review_case_id,
            "status": verification_request.status,
            "request_message": verification_request.request_message,
            "admin_comment": verification_request.admin_comment,
            "candidate_name": candidate.full_name,
            "candidate_email": candidate.email,
            "requested_by": requester.full_name if requester else "Admin initiated review",
            "created_at": verification_request.created_at.isoformat(),
            "decided_at": verification_request.decided_at.isoformat() if verification_request.decided_at else None,
            "certificate": {
                **serialize_certificate(certificate),
                "extracted_text": certificate.extracted_text,
                "file_url": f"/api/certificates/{certificate.id}/file",
            },
        })
    return result


def _apply_admin_certificate_decision(
    db: Session,
    user: User,
    verification_request: CertificateVerificationRequest,
    decision: str,
    comment: str,
):
    certificate = db.query(Certificate).filter(
        Certificate.id == verification_request.certificate_id
    ).first()
    case = (
        db.query(ReviewCase).filter(ReviewCase.id == verification_request.review_case_id).first()
        if verification_request.review_case_id
        else None
    )
    candidate = db.query(User).filter(
        User.id == verification_request.candidate_id
    ).first()
    if not certificate or not candidate:
        raise HTTPException(status_code=404, detail="Certificate review data is no longer available.")

    target_status = {
        "verified": "VERIFIED",
        "rejected": "REJECTED",
        "needs_more_info": "NEEDS_HUMAN_REVIEW",
    }[decision]
    case_status = {
        "verified": "approved",
        "rejected": "rejected",
        "needs_more_info": "more_evidence_requested",
    }[decision]
    status_changed = certificate.status != target_status
    certificate.status = target_status
    if case:
        case.status = case_status
        case.reviewer_id = user.id
        case.reviewer_comment = f"{case.reviewer_comment}\nAdmin review: {comment}".strip()
    verification_request.status = decision
    verification_request.admin_comment = comment
    verification_request.decided_by = user.id
    verification_request.decided_at = datetime.now(timezone.utc)

    revised_card = reissue_proof_card_after_review(db, candidate) if status_changed else None
    if not status_changed:
        db.commit()
    return {
        "ok": True,
        "request_id": verification_request.id,
        "status": verification_request.status,
        "certificate_status": certificate.status,
        "issuer_verification_status": certificate.issuer_verification_status,
        "proof_id": revised_card.proof_id if revised_card else None,
    }


@app.put("/api/admin/certificate-verification-requests/{request_id}")
def decide_admin_certificate_verification_request(
    request_id: int,
    body: AdminVerificationDecisionRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if body.decision not in ("verified", "rejected", "needs_more_info"):
        raise HTTPException(
            status_code=400,
            detail="Decision must be verified, rejected, or needs_more_info.",
        )
    comment = body.comment.strip()
    if not comment:
        raise HTTPException(status_code=400, detail="An admin review note is required.")

    verification_request = db.query(CertificateVerificationRequest).filter(
        CertificateVerificationRequest.id == request_id
    ).first()
    if not verification_request:
        raise HTTPException(status_code=404, detail="Certificate verification request not found.")
    if verification_request.status != "pending":
        raise HTTPException(status_code=409, detail="This certificate request has already been processed.")

    return _apply_admin_certificate_decision(
        db, user, verification_request, body.decision, comment
    )


@app.put("/api/admin/certificates/{certificate_id}/review")
def admin_review_certificate(
    certificate_id: int,
    body: AdminVerificationDecisionRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if body.decision not in ("verified", "rejected", "needs_more_info"):
        raise HTTPException(
            status_code=400,
            detail="Decision must be verified, rejected, or needs_more_info.",
        )
    comment = body.comment.strip()
    if not comment:
        raise HTTPException(status_code=400, detail="An admin review note is required.")

    certificate = db.query(Certificate).filter(Certificate.id == certificate_id).first()
    if not certificate:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    verification_request = db.query(CertificateVerificationRequest).filter(
        CertificateVerificationRequest.certificate_id == certificate.id,
        CertificateVerificationRequest.status == "pending",
    ).order_by(CertificateVerificationRequest.created_at.desc()).first()
    if not verification_request:
        case = db.query(ReviewCase).filter(
            ReviewCase.certificate_id == certificate.id,
            ReviewCase.case_type == "certificate_review",
            ReviewCase.status == "pending",
        ).order_by(ReviewCase.created_at.desc()).first()
        verification_request = CertificateVerificationRequest(
            review_case_id=case.id if case else None,
            certificate_id=certificate.id,
            candidate_id=certificate.user_id,
            request_message="Admin initiated certificate review.",
            status="pending",
        )
        db.add(verification_request)
        db.flush()
    return _apply_admin_certificate_decision(
        db, user, verification_request, body.decision, comment
    )


@app.post("/api/reviews/{case_id}/decide")
def decide_review(case_id: int, body: ReviewActionRequest, user: User = Depends(require_roles("reviewer", "admin")), db: Session = Depends(get_db)):
    case = db.query(ReviewCase).filter(ReviewCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Review case not found.")
    if body.decision not in ("approved", "rejected", "more_evidence_requested"):
        raise HTTPException(status_code=400, detail="Invalid reviewer decision.")
    if case.certificate_id and user.role != "admin" and body.decision != "more_evidence_requested":
        raise HTTPException(
            status_code=403,
            detail="Certificate approval or rejection must be completed by an admin. Request admin verification instead.",
        )
    case.status = body.decision
    case.reviewer_id = user.id
    case.reviewer_comment = body.comment

    status_map = {
        "approved": "VERIFIED",
        "rejected": "REJECTED",
        "more_evidence_requested": "NEEDS_HUMAN_REVIEW",
    }
    new_status = status_map[body.decision]
    card_inputs_changed = False
    if case.evidence_id:
        ev = db.query(EvidenceRecord).filter(EvidenceRecord.id == case.evidence_id).first()
        if ev:
            card_inputs_changed = ev.status != new_status
            ev.status = new_status
            db.add(VerificationDecision(
                evidence_id=ev.id,
                user_id=ev.user_id,
                status=new_status,
                confidence_score=ev.confidence_score,
                explanation=f"Human reviewer ({user.full_name}) decision: {body.decision}. Comment: {body.comment}",
                agent_results={"validation": ev.validation_result, "fraud": ev.fraud_result},
                evidence_refs=[ev.session_id],
                decided_by=f"Reviewer: {user.full_name}",
            ))
    if case.certificate_id:
        cert = db.query(Certificate).filter(Certificate.id == case.certificate_id).first()
        if cert:
            card_inputs_changed = card_inputs_changed or cert.status != new_status
            cert.status = new_status
            if user.role == "admin":
                admin_request = db.query(CertificateVerificationRequest).filter(
                    CertificateVerificationRequest.review_case_id == case.id,
                    CertificateVerificationRequest.status == "pending",
                ).first()
                if admin_request:
                    admin_request.status = {
                        "approved": "verified",
                        "rejected": "rejected",
                        "more_evidence_requested": "needs_more_info",
                    }[body.decision]
                    admin_request.admin_comment = body.comment
                    admin_request.decided_by = user.id
                    admin_request.decided_at = datetime.now(timezone.utc)

    revised_card = None
    if card_inputs_changed:
        candidate = db.query(User).filter(User.id == case.user_id).first()
        if not candidate:
            raise HTTPException(status_code=404, detail="Candidate account not found.")
        revised_card = reissue_proof_card_after_review(db, candidate)
    else:
        db.commit()
    return {
        "ok": True,
        "case_id": case.id,
        "status": case.status,
        "target_status": new_status,
        "proof_id": revised_card.proof_id if revised_card else None,
    }


@app.put("/api/reviewer/evidence/{evidence_id}/status")
def update_evidence_status(
    evidence_id: int,
    body: ReviewerEvidenceStatusRequest,
    user: User = Depends(require_roles("reviewer", "admin")),
    db: Session = Depends(get_db),
):
    allowed_statuses = {"VERIFIED", "NEEDS_HUMAN_REVIEW", "FLAGGED", "REJECTED"}
    new_status = body.status.strip().upper()
    if new_status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of: {', '.join(sorted(allowed_statuses))}.",
        )

    evidence = db.query(EvidenceRecord).filter(EvidenceRecord.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence record not found.")

    old_status = evidence.status
    if old_status == new_status:
        return {"ok": True, "evidence_id": evidence.id, "status": new_status, "proof_id": None}

    evidence.status = new_status
    db.add(VerificationDecision(
        evidence_id=evidence.id,
        user_id=evidence.user_id,
        status=new_status,
        confidence_score=evidence.confidence_score,
        explanation=(
            f"Human reviewer ({user.full_name}) changed evidence status from "
            f"{old_status} to {new_status}. Comment: {body.comment}"
        ),
        agent_results={"validation": evidence.validation_result, "fraud": evidence.fraud_result},
        evidence_refs=[evidence.session_id],
        decided_by=f"Reviewer: {user.full_name}",
    ))
    candidate = db.query(User).filter(User.id == evidence.user_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate account not found.")
    revised_card = reissue_proof_card_after_review(db, candidate)
    return {
        "ok": True,
        "evidence_id": evidence.id,
        "previous_status": old_status,
        "status": new_status,
        "proof_id": revised_card.proof_id if revised_card else None,
    }


@app.post("/api/reviews/{case_id}/tamper-demo")
def run_review_tamper_demo(
    case_id: int,
    user: User = Depends(require_roles("reviewer", "admin")),
    db: Session = Depends(get_db),
):
    case = db.query(ReviewCase).filter(ReviewCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Review case not found.")

    original_payload = {
        "demo_only": True,
        "case_id": case.id,
        "record_type": "synthetic proof-of-work integrity test",
        "work_summary": "Sample verified work record",
    }
    expected_hash, signature_b64 = key_manager.sign_payload(original_payload)
    altered_payload = {
        **original_payload,
        "work_summary": "Altered sample work record",
    }
    result = key_manager.verify_payload(altered_payload, expected_hash, signature_b64)
    return {
        "is_synthetic_demo": True,
        "stored_record_modified": False,
        "result": result["result"],
        "hash_matches": result["hash_matches"],
        "signature_valid": result["signature_valid"],
        "changed_fields": ["work_summary"],
    }


# ---------------------------------------------------------------------------
# Privacy & Employer-Specific Selective Disclosure
# ---------------------------------------------------------------------------

@app.get("/api/privacy")
def get_privacy(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == user.id).first()
    return {
        "show_name": p.show_name,
        "show_college": p.show_college,
        "show_email": p.show_email,
        "show_photo": p.show_photo,
        "show_skills": p.show_skills,
        "show_learning_history": p.show_learning_history,
        "show_project_summaries": p.show_project_summaries,
        "show_duration": p.show_duration,
        "show_certificates": p.show_certificates,
        "updated_at": p.updated_at.isoformat() if p.updated_at else "",
    }


@app.put("/api/privacy")
def update_privacy(body: PrivacyUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == user.id).first()
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(p, k, v)
    log_consent_action(db, user.id, user.id, "PRIVACY_DEFAULTS_UPDATED", changes)
    db.commit()
    return {"ok": True, "changes": changes}


@app.get("/api/shares")
def list_shares(user: User = Depends(require_roles("candidate", "admin")), db: Session = Depends(get_db)):
    q = db.query(EmployerShare)
    if user.role == "candidate":
        q = q.filter(EmployerShare.user_id == user.id)
    rows = q.order_by(EmployerShare.created_at.desc()).all()
    out = []
    for s in rows:
        card = db.query(ProofCard).filter(ProofCard.id == s.proof_card_id).first()
        out.append({
            "id": s.id,
            "proof_card_id": s.proof_card_id,
            "proof_id": card.proof_id if card else "",
            "employer_name": s.employer_name,
            "employer_email": s.employer_email,
            "share_token": s.share_token,
            "share_url": f"{settings.public_app_base_url}/verify/{card.proof_id if card else ''}?token={s.share_token}",
            "reveal_name": s.reveal_name,
            "reveal_college": s.reveal_college,
            "reveal_email": s.reveal_email,
            "reveal_skills": s.reveal_skills,
            "reveal_learning_history": s.reveal_learning_history,
            "reveal_project_summaries": s.reveal_project_summaries,
            "reveal_duration": s.reveal_duration,
            "reveal_certificates": s.reveal_certificates,
            "expires_at": s.expires_at.isoformat() if s.expires_at else "",
            "revoked": s.revoked,
            "created_at": s.created_at.isoformat(),
        })
    return out


@app.post("/api/shares")
def create_share(body: ShareCreateRequest, user: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    card = db.query(ProofCard).filter(ProofCard.id == body.proof_card_id, ProofCard.user_id == user.id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found.")
    tok = f"tok-{uuid.uuid4().hex[:16]}"
    exp = datetime.now(timezone.utc) + timedelta(days=body.expires_days)
    share = EmployerShare(
        proof_card_id=card.id,
        user_id=user.id,
        employer_name=body.employer_name,
        employer_email=body.employer_email,
        share_token=tok,
        reveal_name=body.reveal_name,
        reveal_college=body.reveal_college,
        reveal_email=body.reveal_email,
        reveal_skills=body.reveal_skills,
        reveal_learning_history=body.reveal_learning_history,
        reveal_project_summaries=body.reveal_project_summaries,
        reveal_duration=body.reveal_duration,
        reveal_certificates=body.reveal_certificates,
        expires_at=exp,
    )
    db.add(share)
    db.flush()
    db.add(DisclosureAuditLog(
        proof_card_id=card.id,
        employer_share_id=share.id,
        employer_name=body.employer_name,
        action="SHARE_CREATED",
        fields_disclosed=[k for k in ("reveal_name", "reveal_college", "reveal_email", "reveal_skills", "reveal_certificates") if getattr(share, k)],
        actor_role="candidate",
    ))
    db.commit()
    return {"id": share.id, "share_token": share.share_token, "share_url": f"{settings.public_app_base_url}/verify/{card.proof_id}?token={share.share_token}"}


@app.put("/api/shares/{share_id}")
def update_share(share_id: int, body: ShareUpdateRequest, user: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    share = db.query(EmployerShare).filter(EmployerShare.id == share_id, EmployerShare.user_id == user.id).first()
    if not share:
        raise HTTPException(status_code=404, detail="Employer share not found.")
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(share, k, v)
    db.add(DisclosureAuditLog(
        proof_card_id=share.proof_card_id,
        employer_share_id=share.id,
        employer_name=share.employer_name,
        action="SHARE_REVOKED" if changes.get("revoked") else "SHARE_PERMISSIONS_UPDATED",
        fields_disclosed=[k.replace("reveal_", "") for k in ("reveal_name", "reveal_college", "reveal_email", "reveal_skills", "reveal_learning_history", "reveal_project_summaries", "reveal_duration", "reveal_certificates") if getattr(share, k)],
        actor_role="candidate",
    ))
    db.commit()
    return {"ok": True, "share_id": share.id, "changes": changes}


@app.get("/api/disclosure-audit")
def list_disclosure_audit(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(DisclosureAuditLog)
    if user.role == "candidate":
        card_ids = [c.id for c in db.query(ProofCard.id).filter(ProofCard.user_id == user.id).all()]
        q = q.filter(DisclosureAuditLog.proof_card_id.in_(card_ids or [-1]))
    rows = q.order_by(DisclosureAuditLog.created_at.desc()).limit(40).all()
    return [
        {
            "id": a.id,
            "proof_card_id": a.proof_card_id,
            "employer_name": a.employer_name,
            "action": a.action,
            "fields_disclosed": a.fields_disclosed,
            "actor_role": a.actor_role,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@app.post("/api/access-requests")
def create_access_request(body: AccessRequestCreate, db: Session = Depends(get_db)):
    card = db.query(ProofCard).filter(ProofCard.proof_id == body.proof_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found.")
    req = AccessRequest(
        proof_card_id=card.id,
        employer_name=body.employer_name,
        employer_email=body.employer_email,
        requested_fields=body.requested_fields,
        reason=body.reason,
        status="pending",
    )
    db.add(req)
    db.commit()
    return {"ok": True, "id": req.id, "status": req.status}


@app.get("/api/access-requests")
def list_access_requests(user: User = Depends(require_roles("candidate", "admin")), db: Session = Depends(get_db)):
    q = db.query(AccessRequest)
    if user.role == "candidate":
        card_ids = [c.id for c in db.query(ProofCard.id).filter(ProofCard.user_id == user.id).all()]
        q = q.filter(AccessRequest.proof_card_id.in_(card_ids or [-1]))
    rows = q.order_by(AccessRequest.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "proof_card_id": r.proof_card_id,
            "employer_name": r.employer_name,
            "employer_email": r.employer_email,
            "requested_fields": r.requested_fields,
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Proof-of-Work Cards, Signing, QR & PDF Download
# ---------------------------------------------------------------------------

@app.get("/api/cards")
def list_cards(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(ProofCard)
    if user.role == "candidate":
        q = q.filter(ProofCard.user_id == user.id)
    rows = q.order_by(ProofCard.issued_at.desc()).all()
    role = "owner" if user.role in ("candidate", "admin") else "public"
    return [serialize_card_view(db, c, viewer_role=role) for c in rows]


@app.post("/api/cards/generate")
def generate_card(body: GenerateCardRequest, user: User = Depends(require_roles("candidate", "admin")), db: Session = Depends(get_db)):
    try:
        card = build_proof_card_for_user(db, user, title=body.title, include_evidence_ids=body.evidence_ids)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return serialize_card_view(db, card, viewer_role="owner")


@app.get("/api/cards/{proof_id}/qr.png")
def card_qr_png(proof_id: str, token: Optional[str] = Query(default=None)):
    url = f"{settings.public_app_base_url}/verify/{proof_id}"
    if token:
        url = f"{url}?token={token}"
    png = generate_qr_png_bytes(url)
    return Response(content=png, media_type="image/png")


@app.get("/api/cards/{proof_id}/pdf")
def card_pdf(
    proof_id: str,
    token: Optional[str] = Query(default=None),
    view: str = Query(default="anonymous"),
    db: Session = Depends(get_db),
):
    card = db.query(ProofCard).filter(ProofCard.proof_id == proof_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found.")
    share = None
    viewer_role = "public"
    if token:
        share = db.query(EmployerShare).filter(
            EmployerShare.proof_card_id == card.id,
            EmployerShare.share_token == token,
            EmployerShare.revoked == False,  # noqa: E712
        ).first()
        viewer_role = "employer" if share else "public"
    elif view == "revealed":
        viewer_role = "owner"
    view_data = serialize_card_view(db, card, viewer_role=viewer_role, share=share)
    pdf_bytes = generate_proof_card_pdf(view_data, view_data["verify_url"])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{proof_id}_{view}.pdf"'},
    )


# ---------------------------------------------------------------------------
# Recruiter Independent Verification Endpoint (<60s Verification!)
# ---------------------------------------------------------------------------

@app.get("/api/verify/{proof_id}")
def verify_proof_card(
    proof_id: str,
    token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    t0 = time.perf_counter()
    card = db.query(ProofCard).filter(ProofCard.proof_id == proof_id.strip()).first()
    if not card:
        return {
            "integrity": {
                "result": "UNVERIFIABLE",
                "reason": f"No signed proof record found for Proof ID '{proof_id}'.",
                "key_status": "UNKNOWN",
            },
            "card": None,
            "verification_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    share = None
    token_warning = None
    if token:
        candidate_share = db.query(EmployerShare).filter(
            EmployerShare.proof_card_id == card.id,
            EmployerShare.share_token == token,
        ).first()
        if not candidate_share:
            token_warning = "Provided employer share token is invalid; falling back to default public view."
        elif candidate_share.revoked:
            token_warning = "Access for this employer token has been revoked by the candidate; private fields withheld."
        else:
            exp = candidate_share.expires_at if candidate_share.expires_at.tzinfo else candidate_share.expires_at.replace(tzinfo=timezone.utc)
            if exp < datetime.now(timezone.utc):
                token_warning = "Employer share token has expired; private fields withheld."
            else:
                share = candidate_share

    integrity = key_manager.verify_payload(card.canonical_payload, card.sha256_hash, card.signature_b64)
    if card.status == "revoked":
        integrity["card_status"] = "REVOKED"
    else:
        integrity["card_status"] = "ACTIVE"

    card_view = serialize_card_view(
        db,
        card,
        viewer_role="employer" if share else "public",
        share=share,
        record_audit=True,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    db.add(VerificationMetricEvent(
        proof_id=card.proof_id,
        result=integrity["result"],
        verification_ms=elapsed_ms,
        fields_disclosed_count=len(card_view["disclosed_fields"]),
    ))
    db.commit()

    return {
        "integrity": integrity,
        "card": card_view,
        "token_warning": token_warning,
        "verification_ms": elapsed_ms,
    }


@app.post("/api/verify/tamper-check")
def verify_tampered_payload(body: TamperVerifyRequest, db: Session = Depends(get_db)):
    """Re-computes SHA-256 and verifies Ed25519 signature on a submitted payload."""
    t0 = time.perf_counter()
    card = db.query(ProofCard).filter(ProofCard.proof_id == body.proof_id.strip()).first()
    if not card:
        return {"result": "UNVERIFIABLE", "error": "Original proof record not found."}
    expected_hash = body.expected_sha256 or card.sha256_hash
    sig = body.signature_b64 or card.signature_b64
    res = key_manager.verify_payload(body.payload, expected_hash, sig)
    res["verification_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

    # Identify which fields changed for clear demo explanation
    orig = card.canonical_payload or {}
    changed_fields = []
    for k in set(list(orig.keys()) + list(body.payload.keys())):
        if orig.get(k) != body.payload.get(k):
            changed_fields.append(k)
    res["changed_fields"] = sorted(changed_fields)

    db.add(VerificationMetricEvent(
        proof_id=card.proof_id,
        result=res["result"],
        verification_ms=res["verification_ms"],
        fields_disclosed_count=0,
    ))
    db.commit()
    return res


@app.get("/api/verify/{proof_id}/tamper-sample")
def get_tamper_sample(proof_id: str, db: Session = Depends(get_db)):
    card = db.query(ProofCard).filter(ProofCard.proof_id == proof_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found.")
    altered = copy.deepcopy(card.canonical_payload or {})
    skills = list(altered.get("skills") or [])
    if "Quantum Cryptography (FABRICATED)" not in skills:
        skills.append("Quantum Cryptography (FABRICATED)")
    altered["skills"] = skills
    return {
        "proof_id": card.proof_id,
        "original_payload": card.canonical_payload,
        "altered_payload": altered,
        "expected_sha256": card.sha256_hash,
        "signature_b64": card.signature_b64,
    }


# ---------------------------------------------------------------------------
# Verification Test Lab (Synthetic Evidence Generator)
# ---------------------------------------------------------------------------

@app.get("/api/lab/scenarios")
def lab_scenarios(user: User = Depends(require_roles("admin"))):
    return list(SCENARIOS.values())


@app.post("/api/lab/run/{scenario}")
def lab_run_scenario(
    scenario: str,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    bundle = generate_scenario(scenario)
    records = bundle["records"]
    meta = bundle["meta"]

    per_record = []
    total_ms = 0.0
    statuses = []
    for raw in records:
        res = decision_engine.evaluate_session(raw, peer_sessions=records)
        per_record.append(res)
        total_ms += res["processing_ms"]
        statuses.append(res["status"])

    if "FLAGGED" in statuses:
        final_decision = "FLAGGED"
    elif "NEEDS_HUMAN_REVIEW" in statuses:
        final_decision = "NEEDS_HUMAN_REVIEW"
    else:
        final_decision = "VERIFIED"

    avg_conf = round(sum(r["confidence_score"] for r in per_record) / len(per_record), 1)
    max_risk = round(max(r["risk_score"] for r in per_record), 1)
    expected = meta["expected_decision"]
    matched = (
        (expected == "VERIFIED" and final_decision == "VERIFIED")
        or (expected == "FLAGGED" and final_decision in ("FLAGGED", "NEEDS_HUMAN_REVIEW"))
    )

    run = SyntheticLabRun(
        scenario=scenario,
        persona_label=meta["title"],
        ground_truth=meta["ground_truth"],
        records_count=len(records),
        final_decision=final_decision,
        expected_decision=expected,
        matched_expectation=matched,
        confidence_score=avg_conf,
        risk_score=max_risk,
        processing_ms=round(total_ms, 2),
        agent_findings={
            "record_decisions": [
                {
                    "session_id": r["evidence_refs"][0],
                    "status": r["status"],
                    "confidence_score": r["confidence_score"],
                    "risk_score": r["risk_score"],
                    "explanation": r["explanation"],
                    "extraction": r["agent_results"]["extraction"],
                    "validation": r["agent_results"]["validation"],
                    "fraud": r["agent_results"]["fraud"],
                }
                for r in per_record
            ]
        },
        raw_logs=records,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return {
        "id": run.id,
        "scenario": run.scenario,
        "persona_label": run.persona_label,
        "ground_truth": run.ground_truth,
        "records_count": run.records_count,
        "final_decision": run.final_decision,
        "expected_decision": run.expected_decision,
        "matched_expectation": run.matched_expectation,
        "confidence_score": run.confidence_score,
        "risk_score": run.risk_score,
        "processing_ms": run.processing_ms,
        "agent_findings": run.agent_findings,
        "raw_logs": run.raw_logs,
        "created_at": run.created_at.isoformat(),
        "note": bundle["note"],
    }


@app.get("/api/lab/runs")
def lab_runs_history(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(SyntheticLabRun).order_by(SyntheticLabRun.created_at.desc()).limit(25).all()
    return [
        {
            "id": r.id,
            "scenario": r.scenario,
            "persona_label": r.persona_label,
            "ground_truth": r.ground_truth,
            "records_count": r.records_count,
            "final_decision": r.final_decision,
            "expected_decision": r.expected_decision,
            "matched_expectation": r.matched_expectation,
            "confidence_score": r.confidence_score,
            "risk_score": r.risk_score,
            "processing_ms": r.processing_ms,
            "agent_findings": r.agent_findings,
            "raw_logs": r.raw_logs,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Multilingual Summaries (Bhashini Adapter + EN / MR / HI fallback)
# ---------------------------------------------------------------------------

@app.get("/api/summaries/{proof_id}")
def multilingual_summary(
    proof_id: str,
    lang: str = Query(default="en"),
    db: Session = Depends(get_db),
):
    card = db.query(ProofCard).filter(ProofCard.proof_id == proof_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Proof card not found.")
    uncertain = [c["course_title"] for c in (card.certificate_refs or []) if c.get("issuer_verification_status") != "confirmed"]
    result = bhashini_adapter.generate_summary(
        language=lang,
        skills=card.skills or [],
        verification_status=card.verification_status,
        evidence_count=len(card.evidence_ids or []),
        authenticity_pct=card.authenticity_pct,
        is_synthetic=card.is_synthetic,
        uncertain_notes=uncertain,
    )
    result["adapter_status"] = bhashini_adapter.status()
    result["proof_id"] = card.proof_id
    return result


# ---------------------------------------------------------------------------
# Employer Skill Search (NO college filter or ranking!)
# ---------------------------------------------------------------------------

@app.get("/api/search/candidates")
def search_candidates_by_skill(
    skill: str = Query(default=""),
    status: str = Query(default=""),
    db: Session = Depends(get_db),
):
    """Discover ONLY consenting candidates by demonstrated skills. Never exposes or filters by college."""
    skill_q = skill.strip().lower()
    status_q = status.strip().upper()
    allowed_statuses = {"VERIFIED", "NEEDS_HUMAN_REVIEW", "FLAGGED", "REJECTED"}
    if status_q and status_q not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of: {', '.join(sorted(allowed_statuses))}.",
        )
    consenting_ids = {
        c.user_id
        for c in db.query(ConsentSetting)
        .filter(ConsentSetting.discoverable_by_skill == True, ConsentSetting.recruiter_sharing_enabled == True)  # noqa: E712
        .all()
    }
    cards = db.query(ProofCard).filter(ProofCard.user_id.in_(consenting_ids or [-1]), ProofCard.status == "active").all()
    results = []
    for card in cards:
        if status_q and card.verification_status.upper() != status_q:
            continue
        skills = card.skills or []
        if skill_q and not any(skill_q in s.lower() for s in skills):
            continue
        view = serialize_card_view(db, card, viewer_role="public")
        results.append({
            "proof_id": card.proof_id,
            "title": card.title,
            "candidate_display": view["identity"]["name"],
            "skills": view["skills"],
            "authenticity_pct": card.authenticity_pct,
            "verification_status": card.verification_status,
            "evidence_status_summary": (card.canonical_payload or {}).get("evidence_status_summary", {}),
            "integrity_result": key_manager.verify_payload(
                card.canonical_payload or {},
                card.sha256_hash,
                card.signature_b64,
            )["result"],
            "is_synthetic": card.is_synthetic,
            "evidence_count": len(card.evidence_ids or []),
            "sources": card.sources,
            "verify_url": view["verify_url"],
            "college_policy": "Excluded from search & ranking by design.",
        })
    return {"query": skill, "status": status_q or "ALL", "count": len(results), "results": results}


# ---------------------------------------------------------------------------
# Metrics & Analytics
# ---------------------------------------------------------------------------

@app.get("/api/metrics")
def get_metrics(db: Session = Depends(get_db)):
    synthetic = compute_synthetic_evaluation_metrics(db)
    ev_rows = db.query(EvidenceRecord).all()
    ev_counts = {"VERIFIED": 0, "NEEDS_HUMAN_REVIEW": 0, "FLAGGED": 0, "REJECTED": 0}
    for e in ev_rows:
        ev_counts[e.status] = ev_counts.get(e.status, 0) + 1

    ver_events = db.query(VerificationMetricEvent).all()
    ver_counts = {"AUTHENTIC": 0, "TAMPERED": 0, "UNVERIFIABLE": 0}
    for v in ver_events:
        ver_counts[v.result] = ver_counts.get(v.result, 0) + 1
    avg_verify_ms = round(sum(v.verification_ms for v in ver_events) / len(ver_events), 2) if ver_events else 0.0
    avg_fields = round(sum(v.fields_disclosed_count for v in ver_events) / len(ver_events), 1) if ver_events else 0.0

    reviews_pending = db.query(ReviewCase).filter(ReviewCase.status == "pending").count()
    reviews_total = db.query(ReviewCase).count()

    return {
        "synthetic_benchmark": synthetic,
        "evidence_status_counts": ev_counts,
        "signature_verifications": ver_counts,
        "avg_recruiter_verification_ms": avg_verify_ms,
        "avg_fields_disclosed": avg_fields,
        "reviews_pending": reviews_pending,
        "reviews_total": reviews_total,
        "total_proof_cards": db.query(ProofCard).count(),
        "total_certificates": db.query(Certificate).count(),
    }


# ---------------------------------------------------------------------------
# Yearly Story Summary
# ---------------------------------------------------------------------------

@app.get("/api/story/me")
def yearly_story(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    candidate_breakdown = []
    record_query = db.query(EvidenceRecord)
    if user.role == "admin":
        candidates = db.query(User).filter(User.role == "candidate").order_by(User.full_name.asc()).all()
        candidate_ids = [candidate.id for candidate in candidates]
        records = (
            record_query.filter(EvidenceRecord.user_id.in_(candidate_ids))
            .order_by(EvidenceRecord.started_at.asc())
            .all()
            if candidate_ids
            else []
        )
        records_by_candidate = {candidate.id: [] for candidate in candidates}
        for record in records:
            records_by_candidate[record.user_id].append(record)
        candidate_breakdown = []
        for candidate in candidates:
            candidate_records = records_by_candidate[candidate.id]
            if not candidate_records:
                continue
            candidate_breakdown.append({
                "candidate": candidate.full_name,
                "verified_sessions": sum(r.status == "VERIFIED" for r in candidate_records),
                "total_sessions": len(candidate_records),
                "needs_review": sum(r.status == "NEEDS_HUMAN_REVIEW" for r in candidate_records),
            })
    else:
        records = record_query.filter(EvidenceRecord.user_id == user.id).order_by(EvidenceRecord.started_at.asc()).all()

    verified = [r for r in records if r.status == "VERIFIED"]
    skill_counts: Dict[str, int] = {}
    project_map: Dict[str, int] = {}
    monthly: Dict[str, Dict[str, Any]] = {}
    total_minutes = 0.0
    for r in verified:
        total_minutes += r.duration_minutes or 0
        for s in (r.skills or []):
            skill_counts[s] = skill_counts.get(s, 0) + 1
        proj = r.project_name or "Workspace"
        project_map[proj] = project_map.get(proj, 0) + 1
        mkey = r.started_at.strftime("%Y-%m") if r.started_at else "2026-12"
        if mkey not in monthly:
            monthly[mkey] = {"month": mkey, "sessions": 0, "minutes": 0}
        monthly[mkey]["sessions"] += 1
        monthly[mkey]["minutes"] += int(r.duration_minutes or 0)

    return {
        "candidate": "All candidates" if user.role == "admin" else user.full_name,
        "is_platform_summary": user.role == "admin",
        "candidate_breakdown": candidate_breakdown,
        "year": 2026,
        "verified_sessions": len(verified),
        "total_sessions": len(records),
        "needs_review": sum(r.status == "NEEDS_HUMAN_REVIEW" for r in records),
        "total_hours": round(total_minutes / 60.0, 1),
        "top_skills": [{"skill": k, "count": v} for k, v in sorted(skill_counts.items(), key=lambda x: -x[1])],
        "projects": [{"project": k, "sessions": v} for k, v in sorted(project_map.items(), key=lambda x: -x[1])],
        "timeline": [monthly[k] for k in sorted(monthly.keys())],
        "milestones": [
            {
                "title": r.title,
                "date": r.started_at.strftime("%b %d, %Y") if r.started_at else "",
                "project": r.project_name,
                "candidate": next(
                    (c.full_name for c in candidates if c.id == r.user_id),
                    user.full_name,
                ) if user.role == "admin" else None,
                "skills": r.skills or [],
                "confidence": r.confidence_score,
            }
            for r in verified[:6]
        ],
    }


# ---------------------------------------------------------------------------
# Admin & Demo Reset
# ---------------------------------------------------------------------------

@app.get("/api/admin/overview")
def admin_overview(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.id.asc()).all()
    policies = db.query(VerificationPolicy).order_by(VerificationPolicy.id.asc()).all()
    audits = db.query(ConsentAuditLog).order_by(ConsentAuditLog.created_at.desc()).limit(20).all()
    return {
        "users": [user_summary(u) for u in users],
        "policies": [
            {"id": p.id, "key": p.key, "label": p.label, "description": p.description, "value": p.value}
            for p in policies
        ],
        "recent_activity": [
            {"id": a.id, "user_id": a.user_id, "action": a.action, "details": a.details, "created_at": a.created_at.isoformat()}
            for a in audits
        ],
        "metrics": get_metrics(db),
    }


@app.put("/api/admin/policies/{policy_key}")
def update_policy(policy_key: str, body: PolicyUpdateRequest, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    p = db.query(VerificationPolicy).filter(VerificationPolicy.key == policy_key).first()
    if not p:
        raise HTTPException(status_code=404, detail="Policy not found.")
    p.value = body.value
    db.commit()
    return {"ok": True, "key": p.key, "value": p.value}


@app.post("/api/demo/reset")
def reset_demo(db: Session = Depends(get_db)):
    """Repeatable reset endpoint for hackathon demonstrations."""
    seed_database(db, force_reset=True)
    return {"ok": True, "message": "CertiProof AI demo database reset to clean initial state."}
