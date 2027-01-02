import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from .adapters.rings_adapter import rings_adapter
from .agents.decision_engine import decision_engine
from .config import settings
from .models import (
    AgentRunLog,
    Certificate,
    ConsentAuditLog,
    ConsentSetting,
    DisclosureAuditLog,
    EmployerShare,
    EvidenceRecord,
    PrivacyPreference,
    ProofCard,
    ReviewCase,
    SyntheticLabRun,
    User,
    VerificationDecision,
    VerificationPolicy,
)
from .security import generate_qr_data_uri, key_manager


def _parse_iso(val: str | None) -> datetime:
    if not val:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def get_policy_dict(db: Session) -> Dict[str, float]:
    out = dict(decision_engine.DEFAULT_POLICY)
    rows = db.query(VerificationPolicy).all()
    for r in rows:
        if r.key in out and isinstance(r.value, dict) and "number" in r.value:
            out[r.key] = float(r.value["number"])
    return out


def log_consent_action(db: Session, user_id: int, actor_id: Optional[int], action: str, details: Dict[str, Any]):
    db.add(ConsentAuditLog(user_id=user_id, actor_id=actor_id, action=action, details=details))


def process_raw_sessions_for_user(
    db: Session,
    user: User,
    raw_sessions: List[Dict[str, Any]],
    trigger: str = "manual",
    source_label: str = "RINGS_DEMO_ADAPTER",
) -> AgentRunLog:
    """Shared pipeline: stores sessions, skips duplicates, runs Agents 1-3 + Decision Engine."""
    t0 = time.perf_counter()
    policy = get_policy_dict(db)

    existing_ids = {
        r.session_id
        for r in db.query(EvidenceRecord.session_id).filter(EvidenceRecord.user_id == user.id).all()
    }
    duplicates_skipped = 0
    processed = 0
    status_counts = {"VERIFIED": 0, "NEEDS_HUMAN_REVIEW": 0, "FLAGGED": 0}

    for raw in raw_sessions:
        sid = raw.get("session_id") or f"SES-{uuid.uuid4().hex[:8].upper()}"
        if sid in existing_ids:
            duplicates_skipped += 1
            continue
        existing_ids.add(sid)

        result = decision_engine.evaluate_session(raw, peer_sessions=raw_sessions, policy=policy)
        extracted = result["agent_results"]["extraction"]
        validated = result["agent_results"]["validation"]
        fraud = result["agent_results"]["fraud"]

        rec = EvidenceRecord(
            user_id=user.id,
            source=raw.get("source") or source_label,
            source_provenance=raw.get("source_provenance") or source_label,
            is_synthetic=bool(raw.get("is_synthetic", True)),
            session_id=sid,
            title=extracted["title"],
            summary=raw.get("summary") or extracted["structured_summary"],
            activity_type=extracted["activity_type"],
            skills=extracted["skills"],
            project_name=extracted["project_name"],
            duration_minutes=extracted["duration_minutes"],
            started_at=_parse_iso(raw.get("started_at")),
            ended_at=_parse_iso(raw.get("ended_at")),
            raw_payload=raw,
            extracted_data=extracted,
            validation_result=validated,
            fraud_result=fraud,
            status=result["status"],
            confidence_score=result["confidence_score"],
            ground_truth_label=raw.get("ground_truth_label", ""),
        )
        db.add(rec)
        db.flush()

        db.add(VerificationDecision(
            evidence_id=rec.id,
            user_id=user.id,
            status=result["status"],
            confidence_score=result["confidence_score"],
            explanation=result["explanation"],
            agent_results=result["agent_results"],
            evidence_refs=[sid],
            decided_by="CertiProof Autonomous Pipeline",
        ))

        if result["status"] in ("NEEDS_HUMAN_REVIEW", "FLAGGED"):
            db.add(ReviewCase(
                user_id=user.id,
                evidence_id=rec.id,
                case_type="suspicious_activity" if result["status"] == "FLAGGED" else "evidence_review",
                status="pending",
                priority="high" if result["status"] == "FLAGGED" else "medium",
                risk_score=result["risk_score"],
                reason=result["explanation"],
                agent_findings={
                    "validation": validated,
                    "fraud": fraud,
                },
            ))

        status_counts[result["status"]] = status_counts.get(result["status"], 0) + 1
        processed += 1

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    run_log = AgentRunLog(
        user_id=user.id,
        trigger=trigger,
        source=source_label,
        status="completed",
        records_collected=len(raw_sessions),
        records_processed=processed,
        duplicates_skipped=duplicates_skipped,
        processing_ms=elapsed_ms,
        summary=status_counts,
    )
    db.add(run_log)
    db.commit()
    db.refresh(run_log)
    return run_log


def run_autonomous_agent_for_user(db: Session, user: User, trigger: str = "manual") -> AgentRunLog:
    consent = db.query(ConsentSetting).filter(ConsentSetting.user_id == user.id).first()
    if not consent:
        raise ValueError("Consent settings not initialized for user.")
    if consent.collection_state == "revoked":
        raise PermissionError("Collection consent has been revoked. Re-enable consent to collect evidence.")
    if consent.collection_state == "paused":
        raise PermissionError("Collection is paused. Resume collection before running the autonomous agent.")
    if not consent.rings_enabled:
        raise PermissionError("Rings data collection permission is not granted.")
    if not consent.ai_validation_enabled:
        raise PermissionError("AI validation permission is required before running the verification pipeline.")

    allowed = {
        "rings_enabled": consent.rings_enabled,
        "browser_enabled": consent.browser_enabled,
        "ide_enabled": consent.ide_enabled,
        "git_enabled": consent.git_enabled,
    }
    sessions = rings_adapter.fetch_sessions(user.email, user.persona_tag or "", allowed)
    run_log = process_raw_sessions_for_user(
        db,
        user=user,
        raw_sessions=sessions,
        trigger=trigger,
        source_label="RINGS_DEMO_ADAPTER",
    )
    log_consent_action(
        db,
        user_id=user.id,
        actor_id=user.id,
        action="AUTONOMOUS_AGENT_RUN",
        details={
            "trigger": trigger,
            "collected": run_log.records_collected,
            "processed": run_log.records_processed,
            "duplicates_skipped": run_log.duplicates_skipped,
        },
    )
    db.commit()
    return run_log


def build_proof_card_for_user(
    db: Session,
    user: User,
    title: str = "Verified Proof-of-Work Credential",
    proof_id: Optional[str] = None,
    include_evidence_ids: Optional[List[int]] = None,
    allow_synthetic: bool = True,
) -> ProofCard:
    query = db.query(EvidenceRecord).filter(
        EvidenceRecord.user_id == user.id,
        EvidenceRecord.status == "VERIFIED",
    )
    if include_evidence_ids:
        query = query.filter(EvidenceRecord.id.in_(include_evidence_ids))
    records = query.order_by(EvidenceRecord.started_at.asc()).all()

    if not records:
        raise ValueError(
            "No VERIFIED evidence records exist for this candidate. "
            "Suspicious or pending records cannot automatically generate a verified Proof Card."
        )

    evidence_status_summary = {}
    for (status,) in db.query(EvidenceRecord.status).filter(EvidenceRecord.user_id == user.id).all():
        evidence_status_summary[status] = evidence_status_summary.get(status, 0) + 1
    if evidence_status_summary.get("FLAGGED"):
        card_verification_status = "FLAGGED"
    elif evidence_status_summary.get("NEEDS_HUMAN_REVIEW"):
        card_verification_status = "NEEDS_HUMAN_REVIEW"
    else:
        card_verification_status = "VERIFIED"

    is_synthetic = any(r.is_synthetic for r in records)
    if is_synthetic and not allow_synthetic:
        raise ValueError("Synthetic records cannot be mixed into a non-demo real-world proof card.")

    skills = sorted({s for r in records for s in (r.skills or [])})
    sources = sorted({r.source for r in records})
    work_summaries = [f"{r.title}: {r.summary}" for r in records[:6]]
    contributions = [
        {
            "session_id": r.session_id,
            "title": r.title,
            "project_name": r.project_name,
            "duration_minutes": r.duration_minutes,
            "skills": r.skills,
            "source": r.source,
            "confidence_score": r.confidence_score,
            "date": r.started_at.isoformat() if r.started_at else "",
        }
        for r in records
    ]
    certs = db.query(Certificate).filter(Certificate.user_id == user.id).all()
    cert_refs = [
        {
            "id": c.id,
            "filename": c.filename,
            "issuer": c.issuer or "Unspecified Issuer",
            "course_title": c.course_title or c.filename,
            "certificate_id_code": c.certificate_id_code,
            "issue_date": c.issue_date,
            "issuer_verification_status": c.issuer_verification_status,
            "status": c.status,
        }
        for c in certs
    ]

    avg_conf = round(sum(r.confidence_score for r in records) / len(records), 1)
    pid = proof_id or f"CP-2027-{uuid.uuid4().hex[:8].upper()}"
    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + timedelta(days=365)

    limitations = [
        "Digital signature proves record integrity after signing, not personal authorship.",
        "Anomaly detection evaluates metadata signals and cannot guarantee zero copied code.",
        "Certificates are only issuer-confirmed when explicitly marked 'confirmed'.",
    ]
    if is_synthetic:
        limitations.insert(0, "DEMONSTRATION RECORD: Built from clearly labelled simulated Rings demo sessions.")
    if card_verification_status != "VERIFIED":
        limitations.append(
            "Only VERIFIED sessions are included as work claims; other evidence remains separately labeled by status."
        )

    # Canonical signed payload — NEVER includes raw secrets or private source code
    canonical_payload = {
        "proof_id": pid,
        "schema_version": "1.0",
        "title": title,
        "verification_status": card_verification_status,
        "evidence_status_summary": evidence_status_summary,
        "authenticity_pct": avg_conf,
        "is_synthetic": is_synthetic,
        "skills": skills,
        "work_summaries": work_summaries,
        "sources": sources,
        "evidence_session_ids": [r.session_id for r in records],
        "certificate_refs": cert_refs,
        "issued_at": issued_at.isoformat(),
        "key_id": key_manager.key_id,
    }

    sha256_hash, sig_b64 = key_manager.sign_payload(canonical_payload)

    card = ProofCard(
        proof_id=pid,
        user_id=user.id,
        title=title,
        skills=skills,
        work_summaries=work_summaries,
        contributions=contributions,
        sources=sources,
        certificate_refs=cert_refs,
        evidence_ids=[r.id for r in records],
        verification_status=card_verification_status,
        authenticity_pct=avg_conf,
        is_synthetic=is_synthetic,
        limitations=limitations,
        canonical_payload=canonical_payload,
        sha256_hash=sha256_hash,
        signature_b64=sig_b64,
        key_id=key_manager.key_id,
        status="active",
        issued_at=issued_at,
        expires_at=expires_at,
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


def reissue_proof_card_after_review(db: Session, user: User) -> Optional[ProofCard]:
    active_cards = db.query(ProofCard).filter(
        ProofCard.user_id == user.id,
        ProofCard.status == "active",
    ).order_by(ProofCard.issued_at.desc()).all()
    title = active_cards[0].title if active_cards else "Reviewer-Approved Proof-of-Work Card"
    for card in active_cards:
        card.status = "revoked"
    db.flush()

    has_verified_evidence = db.query(EvidenceRecord.id).filter(
        EvidenceRecord.user_id == user.id,
        EvidenceRecord.status == "VERIFIED",
    ).first()
    if not has_verified_evidence:
        db.commit()
        return None

    return build_proof_card_for_user(db, user, title=title)


def serialize_card_view(
    db: Session,
    card: ProofCard,
    viewer_role: str = "public",
    share: Optional[EmployerShare] = None,
    record_audit: bool = False,
) -> Dict[str, Any]:
    """Server-side selective disclosure enforcement.

    Private fields are NEVER sent in the JSON payload unless explicitly permitted
    by the candidate's default privacy settings or the specific employer share token.
    """
    owner = db.query(User).filter(User.id == card.user_id).first()
    prefs = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == card.user_id).first()

    if viewer_role == "owner":
        allow = {
            "name": True,
            "college": True,
            "email": True,
            "photo": True,
            "skills": True,
            "learning_history": True,
            "project_summaries": True,
            "duration": True,
            "certificates": True,
        }
        audience_label = "Candidate (Owner Full View)"
    elif share is not None:
        allow = {
            "name": share.reveal_name,
            "college": share.reveal_college,
            "email": share.reveal_email,
            "photo": share.reveal_photo,
            "skills": share.reveal_skills,
            "learning_history": share.reveal_learning_history,
            "project_summaries": share.reveal_project_summaries,
            "duration": share.reveal_duration,
            "certificates": share.reveal_certificates,
        }
        audience_label = f"Employer Token: {share.employer_name}"
    else:
        allow = {
            "name": bool(prefs.show_name) if prefs else False,
            "college": bool(prefs.show_college) if prefs else False,
            "email": bool(prefs.show_email) if prefs else False,
            "photo": bool(prefs.show_photo) if prefs else False,
            "skills": bool(prefs.show_skills) if prefs else True,
            "learning_history": bool(prefs.show_learning_history) if prefs else True,
            "project_summaries": bool(prefs.show_project_summaries) if prefs else True,
            "duration": bool(prefs.show_duration) if prefs else False,
            "certificates": bool(prefs.show_certificates) if prefs else True,
        }
        audience_label = "Public QR Verification View"

    identity = {
        "name": owner.full_name if (owner and allow["name"]) else "Anonymous Candidate (Hidden)",
        "college": owner.college if (owner and allow["college"]) else "Hidden by Candidate Policy",
        "email": owner.email if (owner and allow["email"]) else "Hidden by Candidate Policy",
        "headline": owner.headline if owner else "",
        "is_name_revealed": allow["name"],
        "is_college_revealed": allow["college"],
        "is_email_revealed": allow["email"],
    }

    contributions = []
    for c in (card.contributions or []):
        row = {
            "session_id": c.get("session_id"),
            "title": c.get("title"),
            "project_name": c.get("project_name") if allow["project_summaries"] else "Hidden Project",
            "skills": c.get("skills") if allow["skills"] else [],
            "source": c.get("source"),
            "confidence_score": c.get("confidence_score"),
            "date": c.get("date") if allow["learning_history"] else "",
        }
        if allow["duration"]:
            row["duration_minutes"] = c.get("duration_minutes")
        contributions.append(row)

    disclosed_fields = [k for k, v in allow.items() if v]
    verify_url = f"{settings.public_app_base_url}/verify/{card.proof_id}"
    if share is not None:
        verify_url = f"{verify_url}?token={share.share_token}"

    if record_audit:
        db.add(DisclosureAuditLog(
            proof_card_id=card.id,
            employer_share_id=share.id if share else None,
            employer_name=share.employer_name if share else audience_label,
            action="CARD_VIEWED",
            fields_disclosed=disclosed_fields,
            actor_role=viewer_role,
        ))
        db.commit()

    return {
        "id": card.id,
        "proof_id": card.proof_id,
        "title": card.title,
        "status": card.status,
        "verification_status": card.verification_status,
        "evidence_status_summary": (card.canonical_payload or {}).get("evidence_status_summary", {}),
        "authenticity_pct": card.authenticity_pct,
        "is_synthetic": card.is_synthetic,
        "audience": audience_label,
        "identity": identity,
        "disclosed_fields": disclosed_fields,
        "skills": card.skills if allow["skills"] else [],
        "work_summaries": card.work_summaries if allow["project_summaries"] else [],
        "contributions": contributions,
        "sources": card.sources,
        "certificate_refs": card.certificate_refs if allow["certificates"] else [],
        "limitations": card.limitations,
        "what_it_proves": [
            "Cryptographic integrity: canonical signed record has not been altered since signing.",
            f"Provenance: signed by active Ed25519 key '{card.key_id}'.",
            f"Evidence checks: passed extraction, consistency validation, and anomaly rules across {len(card.evidence_ids or [])} session(s).",
            "Selective disclosure: only candidate-authorized fields are included in this response.",
        ],
        "what_it_does_not_prove": [
            "That the candidate personally wrote or performed every action without assistance.",
            "That zero code or text was copied from external sources.",
            "Global mastery beyond the specifically observed tasks and projects.",
            "Issuer authenticity of certificates unless explicitly marked 'confirmed' by the issuer.",
            "Evidence outside the VERIFIED work summaries shown on this card.",
        ],
        "sha256_hash": card.sha256_hash,
        "signature_b64": card.signature_b64,
        "key_id": card.key_id,
        "public_key_fingerprint": key_manager.public_key_fingerprint(),
        "issued_at": card.issued_at.isoformat() if card.issued_at else "",
        "expires_at": card.expires_at.isoformat() if card.expires_at else "",
        "verify_url": verify_url,
        "qr_data_uri": generate_qr_data_uri(verify_url),
        "canonical_payload": card.canonical_payload,
    }


def compute_synthetic_evaluation_metrics(db: Session) -> Dict[str, Any]:
    """Calculates real metrics from persisted SyntheticLabRun records (never fabricated)."""
    runs = db.query(SyntheticLabRun).order_by(SyntheticLabRun.created_at.desc()).all()
    if not runs:
        return {
            "total_runs": 0,
            "genuine_accepted": 0,
            "genuine_total": 0,
            "padded_flagged": 0,
            "padded_total": 0,
            "scripted_flagged": 0,
            "scripted_total": 0,
            "false_positive_rate": 0.0,
            "false_negative_rate": 0.0,
            "validation_accuracy": 0.0,
            "human_review_count": 0,
            "avg_processing_ms": 0.0,
            "methodology": "Run scenarios in the Verification Test Lab to populate evaluation metrics.",
        }

    genuine_total = genuine_accepted = genuine_fp = 0
    padded_total = padded_flagged = padded_fn = 0
    scripted_total = scripted_flagged = scripted_fn = 0
    review_count = 0

    for r in runs:
        if r.final_decision == "NEEDS_HUMAN_REVIEW":
            review_count += 1
        if r.scenario == "genuine_worker":
            genuine_total += 1
            if r.final_decision == "VERIFIED":
                genuine_accepted += 1
            else:
                genuine_fp += 1
        elif r.scenario == "padded_profile":
            padded_total += 1
            if r.final_decision in ("FLAGGED", "NEEDS_HUMAN_REVIEW"):
                padded_flagged += 1
            else:
                padded_fn += 1
        elif r.scenario == "scripted_fake":
            scripted_total += 1
            if r.final_decision in ("FLAGGED", "NEEDS_HUMAN_REVIEW"):
                scripted_flagged += 1
            else:
                scripted_fn += 1

    neg_total = padded_total + scripted_total
    correct = genuine_accepted + padded_flagged + scripted_flagged
    total = len(runs)
    fpr = (genuine_fp / genuine_total) if genuine_total else 0.0
    fnr = ((padded_fn + scripted_fn) / neg_total) if neg_total else 0.0
    acc = (correct / total) if total else 0.0
    avg_ms = sum(r.processing_ms for r in runs) / total

    return {
        "total_runs": total,
        "genuine_accepted": genuine_accepted,
        "genuine_total": genuine_total,
        "padded_flagged": padded_flagged,
        "padded_total": padded_total,
        "scripted_flagged": scripted_flagged,
        "scripted_total": scripted_total,
        "false_positive_rate": round(fpr * 100, 1),
        "false_negative_rate": round(fnr * 100, 1),
        "validation_accuracy": round(acc * 100, 1),
        "human_review_count": review_count,
        "avg_processing_ms": round(avg_ms, 2),
        "dataset_label": "SYNTHETIC_LAB_EVALUATION_ONLY",
        "methodology": (
            "Computed strictly from labelled Synthetic Evidence Generator runs processed through the exact same "
            "Extraction, Validation, and Fraud Detection pipeline as Rings demo sessions. "
            "These metrics reflect synthetic test-bench behavior, NOT real-world production fraud rates."
        ),
    }
