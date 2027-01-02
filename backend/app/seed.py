import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from synthetic_evidence_generator import generate_scenario

from .agents.certificate_agent import certificate_agent
from .agents.decision_engine import decision_engine
from .config import settings
from .database import Base, engine
from .models import (
    Certificate,
    CertificateVerificationRequest,
    ConsentSetting,
    DisclosureAuditLog,
    EmployerShare,
    IssuerEscalation,
    PrivacyPreference,
    ProofCard,
    ReviewCase,
    SyntheticLabRun,
    User,
    VerificationMetricEvent,
    VerificationPolicy,
)
from .security import hash_password, key_manager, sha256_bytes
from .services import (
    build_proof_card_for_user,
    log_consent_action,
    run_autonomous_agent_for_user,
)


def _create_user(
    db: Session,
    email: str,
    full_name: str,
    role: str,
    college: str = "",
    organization: str = "",
    headline: str = "",
    bio: str = "",
    persona_tag: str = "",
) -> User:
    pw_hash, pw_salt = hash_password(settings.demo_password)
    user = User(
        email=email,
        full_name=full_name,
        role=role,
        password_hash=pw_hash,
        password_salt=pw_salt,
        college=college,
        organization=organization,
        headline=headline,
        bio=bio,
        persona_tag=persona_tag,
    )
    db.add(user)
    db.flush()

    consent = ConsentSetting(
        user_id=user.id,
        rings_enabled=(role == "candidate"),
        browser_enabled=(role == "candidate"),
        ide_enabled=(role == "candidate"),
        git_enabled=(role == "candidate"),
        ai_validation_enabled=(role == "candidate"),
        recruiter_sharing_enabled=(persona_tag == "genuine"),
        discoverable_by_skill=(persona_tag == "genuine"),
        collection_state="active" if role == "candidate" else "paused",
        rings_connected=(role == "candidate"),
        rings_mode="demo",
    )
    # Default privacy: name, college, and email hidden!
    privacy = PrivacyPreference(
        user_id=user.id,
        show_name=False,
        show_college=False,
        show_email=False,
        show_photo=False,
        show_skills=True,
        show_learning_history=True,
        show_project_summaries=True,
        show_duration=False,
        show_certificates=True,
    )
    db.add(consent)
    db.add(privacy)
    log_consent_action(
        db,
        user_id=user.id,
        actor_id=user.id,
        action="INITIAL_CONSENT_CONFIGURED",
        details={"mode": "demo", "default_identity_hidden": True},
    )
    return user


def _run_synthetic_seed(db: Session, scenario: str, seed_num: int):
    bundle = generate_scenario(scenario, seed=seed_num)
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

    # Aggregate scenario decision conservatively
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
                    "validation": r["agent_results"]["validation"],
                    "fraud": r["agent_results"]["fraud"],
                }
                for r in per_record
            ]
        },
        raw_logs=records,
    )
    db.add(run)


def _seed_lab_history(db: Session):
    for seed_num in (11, 27):
        for scenario in ("genuine_worker", "padded_profile", "scripted_fake"):
            _run_synthetic_seed(db, scenario, seed_num)
    db.commit()


def _mark_aarav_certificate_refs_verified(refs):
    updated_refs = []
    changed = False
    for ref in refs or []:
        if (
            isinstance(ref, dict)
            and ref.get("certificate_id_code") == "NPTEL26-CS-4418"
            and ref.get("status") != "VERIFIED"
        ):
            updated_refs.append({**ref, "status": "VERIFIED"})
            changed = True
        else:
            updated_refs.append(ref)
    return updated_refs, changed


def _mark_aarav_nptel_verified(db: Session) -> None:
    aarav = db.query(User).filter(User.email == "aarav@demo.certiproof.in").first()
    if aarav is None:
        return

    certificates = db.query(Certificate).filter(
        Certificate.user_id == aarav.id,
        Certificate.certificate_id_code == "NPTEL26-CS-4418",
    ).all()
    if not certificates:
        return

    admin = db.query(User).filter(User.email == "admin@demo.certiproof.in").first()
    certificate_ids = [certificate.id for certificate in certificates]
    changed = False
    decided_at = datetime.now(timezone.utc)

    for certificate in certificates:
        if certificate.status != "VERIFIED":
            certificate.status = "VERIFIED"
            changed = True

    for verification_request in db.query(CertificateVerificationRequest).filter(
        CertificateVerificationRequest.certificate_id.in_(certificate_ids),
        CertificateVerificationRequest.status == "pending",
    ).all():
        verification_request.status = "verified"
        verification_request.admin_comment = "Marked verified in the demo seed data."
        verification_request.decided_by = admin.id if admin else None
        verification_request.decided_at = decided_at
        changed = True

    for review_case in db.query(ReviewCase).filter(
        ReviewCase.certificate_id.in_(certificate_ids),
        ReviewCase.status == "pending",
    ).all():
        review_case.status = "approved"
        review_case.reviewer_id = admin.id if admin else None
        review_case.reviewer_comment = "\n".join(filter(None, [
            review_case.reviewer_comment,
            "Marked verified in the demo seed data.",
        ]))
        changed = True

    for card in db.query(ProofCard).filter(ProofCard.user_id == aarav.id).all():
        card_refs = card.certificate_refs or []
        payload = dict(card.canonical_payload or {})
        payload_refs = payload.get("certificate_refs") or []
        updated_card_refs, card_refs_changed = _mark_aarav_certificate_refs_verified(card_refs)
        updated_payload_refs, payload_refs_changed = _mark_aarav_certificate_refs_verified(payload_refs)
        if card_refs_changed or payload_refs_changed:
            card.certificate_refs = updated_card_refs
            payload["certificate_refs"] = updated_payload_refs
            payload["key_id"] = key_manager.key_id
            card.canonical_payload = payload
            card.sha256_hash, card.signature_b64 = key_manager.sign_payload(payload)
            card.key_id = key_manager.key_id
            changed = True

    if changed:
        db.commit()


def seed_database(db: Session, force_reset: bool = False):
    if force_reset:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
    elif db.query(User).first() is not None:
        _mark_aarav_nptel_verified(db)
        if db.query(SyntheticLabRun.id).first() is None:
            _seed_lab_history(db)
        return

    # Policies
    policies = [
        ("auto_verify_min_confidence", "Auto-Verify Min Confidence", "Minimum weighted confidence score for automatic VERIFIED status.", {"number": 74.0}),
        ("flag_min_risk", "Flagged Risk Threshold", "Fraud risk score at or above which records are automatically FLAGGED.", {"number": 55.0}),
        ("review_min_risk", "Human Review Risk Threshold", "Fraud risk score routing evidence to human review.", {"number": 25.0}),
        ("require_issuer_consent", "Require Consent Before Issuer Escalation", "Always obtain candidate approval before contacting certificate issuers.", {"enabled": True}),
    ]
    for key, label, desc, val in policies:
        db.add(VerificationPolicy(key=key, label=label, description=desc, value=val))

    # Demo Users
    aarav = _create_user(
        db,
        email="aarav@demo.certiproof.in",
        full_name="Aarav Sharma",
        role="candidate",
        college="Pune Institute of Engineering & Computing",
        headline="Backend & Data Engineer (Python, FastAPI, SQL)",
        bio="Builds reliable ETL pipelines, parameterized SQL APIs, and automated pytest suites.",
        persona_tag="genuine",
    )
    riya = _create_user(
        db,
        email="riya@demo.certiproof.in",
        full_name="Riya Sharma",
        role="candidate",
        college="Metro College of Technology",
        headline="ML & Cloud Enthusiast (Suspicious Demo Persona)",
        bio="Demo persona exhibiting repetitive scripted telemetry, padded durations, and quiz retry bursts.",
        persona_tag="suspicious",
    )
    nitin = _create_user(
        db,
        email="nitin@demo.certiproof.in",
        full_name="Nitin Bhardhawj",
        role="candidate",
        college="National Institute of Applied Sciences",
        headline="Data Analyst (Uncertain Evidence Demo Persona)",
        bio="Demo persona with partial genuine sessions plus an unverified certificate pending issuer confirmation.",
        persona_tag="uncertain",
    )
    reviewer = _create_user(
        db,
        email="reviewer@demo.certiproof.in",
        full_name="Dr. Meera Kulkarni",
        role="reviewer",
        organization="CertiProof Independent Review Board",
        headline="Senior Verification Auditor",
        persona_tag="staff",
    )
    _create_user(
        db,
        email="recruiter@demo.certiproof.in",
        full_name="Vikram Deshmukh",
        role="recruiter",
        organization="Employer A — FinPulse Labs",
        headline="Technical Hiring Lead",
        persona_tag="staff",
    )
    _create_user(
        db,
        email="recruiterb@demo.certiproof.in",
        full_name="Ananya Rao",
        role="recruiter",
        organization="Employer B — CloudScale Systems",
        headline="Staff Talent Partner",
        persona_tag="staff",
    )
    _create_user(
        db,
        email="admin@demo.certiproof.in",
        full_name="CertiProof Admin",
        role="admin",
        organization="INCURSION 2027 Platform Ops",
        headline="Trust & Policy Administrator",
        persona_tag="staff",
    )
    db.commit()

    # Run real autonomous agent pipeline for all three candidate personas
    run_autonomous_agent_for_user(db, aarav, trigger="seed_initialization")
    run_autonomous_agent_for_user(db, riya, trigger="seed_initialization")
    run_autonomous_agent_for_user(db, nitin, trigger="seed_initialization")

    # Seed Nitin's uncertain certificate (no live IBM verification claimed!)
    nitin_cert_text = (
        "Issuer: IBM SkillsBuild (Demo Upload)\n"
        "Candidate: Nitin Bhardhawj\n"
        "Course: Applied Data Science & Apache Spark\n"
        "Certificate ID: IBM-DS-2026-9941\n"
        "Issue Date: \n"
    )
    nitin_report = certificate_agent.run(
        issuer="IBM SkillsBuild",
        candidate_name="Nitin Bhardhawj",
        certificate_id_code="IBM-DS-2026-9941",
        issue_date="",
        course_title="Applied Data Science & Apache Spark",
        extracted_text=nitin_cert_text,
        metadata={"producer": "Demo Upload Seed"},
        is_duplicate=False,
        expected_candidate_name=nitin.full_name,
    )
    nitin_cert = Certificate(
        user_id=nitin.id,
        filename="ibm_spark_certificate_nitin.pdf",
        content_type="application/pdf",
        file_sha256=sha256_bytes(nitin_cert_text.encode("utf-8")),
        extracted_text=nitin_cert_text,
        issuer="IBM SkillsBuild",
        candidate_name="Nitin Bhardhawj",
        certificate_id_code="IBM-DS-2026-9941",
        issue_date="",
        course_title="Applied Data Science & Apache Spark",
        missing_fields=nitin_report["missing_fields"],
        flags=nitin_report["flags"],
        is_duplicate=False,
        status=nitin_report["status"],
        confidence_score=nitin_report["confidence_score"],
        issuer_verification_status="unverified",
        verification_url=nitin_report["verification_url"],
        agent_report=nitin_report,
    )
    db.add(nitin_cert)
    db.flush()

    db.add(IssuerEscalation(
        certificate_id=nitin_cert.id,
        user_id=nitin.id,
        issuer_name="IBM SkillsBuild",
        candidate_consented=False,
        status="awaiting_consent",
        request_note="Issue date missing and independent issuer confirmation not yet available. Awaiting candidate consent to escalate.",
        reviewer_id=reviewer.id,
    ))
    db.add(ReviewCase(
        user_id=nitin.id,
        certificate_id=nitin_cert.id,
        case_type="certificate_review",
        status="pending",
        priority="medium",
        risk_score=38.0,
        reason="Certificate missing issue date and lacks confirmed issuer verification.",
        agent_findings=nitin_report,
    ))

    # Aarav's genuine certificate metadata
    aarav_cert_text = (
        "Issuer: NPTEL / IIT Madras (Demo Upload)\n"
        "Candidate: Aarav Sharma\n"
        "Course: Programming, Data Structures & SQL\n"
        "Certificate ID: NPTEL26-CS-4418\n"
        "Issue Date: 2026-11-15\n"
    )
    aarav_report = certificate_agent.run(
        issuer="NPTEL / IIT Madras",
        candidate_name="Aarav Sharma",
        certificate_id_code="NPTEL26-CS-4418",
        issue_date="2026-11-15",
        course_title="Programming, Data Structures & SQL",
        extracted_text=aarav_cert_text,
        metadata={"producer": "Demo Upload Seed"},
        is_duplicate=False,
        expected_candidate_name=aarav.full_name,
    )
    aarav_cert = Certificate(
        user_id=aarav.id,
        filename="nptel_python_sql_aarav.pdf",
        content_type="application/pdf",
        file_sha256=sha256_bytes(aarav_cert_text.encode("utf-8")),
        extracted_text=aarav_cert_text,
        issuer="NPTEL / IIT Madras",
        candidate_name="Aarav Sharma",
        certificate_id_code="NPTEL26-CS-4418",
        issue_date="2026-11-15",
        course_title="Programming, Data Structures & SQL",
        missing_fields=aarav_report["missing_fields"],
        flags=aarav_report["flags"],
        is_duplicate=False,
        status="VERIFIED",
        confidence_score=aarav_report["confidence_score"],
        issuer_verification_status="unverified",
        verification_url=aarav_report["verification_url"],
        agent_report=aarav_report,
    )
    db.add(aarav_cert)
    db.commit()

    # Issue Aarav's genuine cryptographically signed Proof Card
    aarav_card = build_proof_card_for_user(
        db,
        aarav,
        title="Python & SQL Engineering — Proof-of-Work Card",
        proof_id="CP-2027-AARAV-01",
    )
    build_proof_card_for_user(
        db,
        nitin,
        title="Verified Work & Pending Review Summary",
        proof_id="CP-2027-NITIN-01",
    )

    # Create Employer A and Employer B shares — both start ANONYMOUS by default
    exp = datetime.now(timezone.utc) + timedelta(days=30)
    share_a = EmployerShare(
        proof_card_id=aarav_card.id,
        user_id=aarav.id,
        employer_name="Employer A — FinPulse Labs",
        employer_email="recruiter@demo.certiproof.in",
        share_token="tok-employer-a-aarav-2027",
        reveal_name=False,
        reveal_college=False,
        reveal_email=False,
        reveal_skills=True,
        reveal_learning_history=True,
        reveal_project_summaries=True,
        reveal_duration=False,
        reveal_certificates=True,
        expires_at=exp,
    )
    share_b = EmployerShare(
        proof_card_id=aarav_card.id,
        user_id=aarav.id,
        employer_name="Employer B — CloudScale Systems",
        employer_email="recruiterb@demo.certiproof.in",
        share_token="tok-employer-b-aarav-2027",
        reveal_name=False,
        reveal_college=False,
        reveal_email=False,
        reveal_skills=True,
        reveal_learning_history=True,
        reveal_project_summaries=True,
        reveal_duration=False,
        reveal_certificates=True,
        expires_at=exp,
    )
    db.add_all([share_a, share_b])
    db.flush()
    db.add(DisclosureAuditLog(
        proof_card_id=aarav_card.id,
        employer_share_id=share_a.id,
        employer_name=share_a.employer_name,
        action="SHARE_CREATED_ANONYMOUS",
        fields_disclosed=["skills", "learning_history", "project_summaries", "certificates"],
        actor_role="candidate",
    ))
    db.add(DisclosureAuditLog(
        proof_card_id=aarav_card.id,
        employer_share_id=share_b.id,
        employer_name=share_b.employer_name,
        action="SHARE_CREATED_ANONYMOUS",
        fields_disclosed=["skills", "learning_history", "project_summaries", "certificates"],
        actor_role="candidate",
    ))

    # Populate initial labelled Synthetic Lab evaluation runs (2 seeds x 3 personas = 6 runs)
    _seed_lab_history(db)

    # Record initial verification metric sample
    db.add(VerificationMetricEvent(
        proof_id=aarav_card.proof_id,
        result="AUTHENTIC",
        verification_ms=11.4,
        fields_disclosed_count=4,
    ))
    db.commit()
