from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Float, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, index=True)  # candidate, reviewer, recruiter, admin
    password_hash = Column(String(255), nullable=False)
    password_salt = Column(String(64), nullable=False)
    college = Column(String(255), default="")
    organization = Column(String(255), default="")
    headline = Column(String(255), default="")
    bio = Column(Text, default="")
    persona_tag = Column(String(64), default="")  # genuine, suspicious, uncertain, staff
    created_at = Column(DateTime, default=utcnow)

    consent = relationship("ConsentSetting", back_populates="user", uselist=False, cascade="all, delete-orphan")
    privacy = relationship("PrivacyPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String(128), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class ConsentSetting(Base):
    __tablename__ = "consent_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    rings_enabled = Column(Boolean, default=False)
    browser_enabled = Column(Boolean, default=False)
    ide_enabled = Column(Boolean, default=False)
    git_enabled = Column(Boolean, default=False)
    ai_validation_enabled = Column(Boolean, default=False)
    recruiter_sharing_enabled = Column(Boolean, default=False)
    discoverable_by_skill = Column(Boolean, default=False)
    collection_state = Column(String(32), default="paused")  # active, paused, revoked
    rings_connected = Column(Boolean, default=False)
    rings_mode = Column(String(32), default="demo")  # demo, disconnected, local_export
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="consent")


class ConsentAuditLog(Base):
    __tablename__ = "consent_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(128), nullable=False)
    details = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class PrivacyPreference(Base):
    __tablename__ = "privacy_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    show_name = Column(Boolean, default=False)
    show_college = Column(Boolean, default=False)
    show_email = Column(Boolean, default=False)
    show_photo = Column(Boolean, default=False)
    show_skills = Column(Boolean, default=True)
    show_learning_history = Column(Boolean, default=True)
    show_project_summaries = Column(Boolean, default=True)
    show_duration = Column(Boolean, default=False)
    show_certificates = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="privacy")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source = Column(String(64), nullable=False, index=True)  # RINGS_DEMO_ADAPTER, LOCAL_EXPORT, SYNTHETIC_TEST_DATA
    source_provenance = Column(String(255), nullable=False)
    is_synthetic = Column(Boolean, default=False, index=True)
    session_id = Column(String(128), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    summary = Column(Text, default="")
    activity_type = Column(String(64), default="work_session")
    skills = Column(JSON, default=list)
    project_name = Column(String(255), default="")
    duration_minutes = Column(Float, default=0.0)
    started_at = Column(DateTime, nullable=False)
    ended_at = Column(DateTime, nullable=False)
    raw_payload = Column(JSON, default=dict)
    extracted_data = Column(JSON, default=dict)
    validation_result = Column(JSON, default=dict)
    fraud_result = Column(JSON, default=dict)
    status = Column(String(64), default="PENDING", index=True)  # PENDING, VERIFIED, NEEDS_HUMAN_REVIEW, FLAGGED, REJECTED
    confidence_score = Column(Float, default=0.0)
    ground_truth_label = Column(String(64), default="")  # For synthetic evaluation
    created_at = Column(DateTime, default=utcnow)


class AgentRunLog(Base):
    __tablename__ = "agent_run_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    trigger = Column(String(64), default="manual")
    source = Column(String(64), default="RINGS_DEMO_ADAPTER")
    status = Column(String(32), default="completed")
    records_collected = Column(Integer, default=0)
    records_processed = Column(Integer, default=0)
    duplicates_skipped = Column(Integer, default=0)
    processing_ms = Column(Float, default=0.0)
    summary = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class VerificationDecision(Base):
    __tablename__ = "verification_decisions"

    id = Column(Integer, primary_key=True, index=True)
    evidence_id = Column(Integer, ForeignKey("evidence_records.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(64), nullable=False)  # VERIFIED, NEEDS_HUMAN_REVIEW, FLAGGED, REJECTED
    confidence_score = Column(Float, default=0.0)
    explanation = Column(Text, default="")
    agent_results = Column(JSON, default=dict)
    evidence_refs = Column(JSON, default=list)
    decided_by = Column(String(128), default="decision_engine")
    created_at = Column(DateTime, default=utcnow)


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), default="")
    content_type = Column(String(128), default="application/pdf")
    file_sha256 = Column(String(64), default="")
    extracted_text = Column(Text, default="")
    issuer = Column(String(255), default="")
    candidate_name = Column(String(255), default="")
    certificate_id_code = Column(String(128), index=True, default="")
    issue_date = Column(String(64), default="")
    course_title = Column(String(255), default="")
    missing_fields = Column(JSON, default=list)
    flags = Column(JSON, default=list)
    is_duplicate = Column(Boolean, default=False)
    status = Column(String(64), default="NEEDS_HUMAN_REVIEW")
    confidence_score = Column(Float, default=0.0)
    issuer_verification_status = Column(String(64), default="unverified")  # unverified, escalated, confirmed, rejected, unanswered
    verification_url = Column(String(512), default="")
    agent_report = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class IssuerEscalation(Base):
    __tablename__ = "issuer_escalations"

    id = Column(Integer, primary_key=True, index=True)
    certificate_id = Column(Integer, ForeignKey("certificates.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    issuer_name = Column(String(255), nullable=False)
    candidate_consented = Column(Boolean, default=False)
    consent_timestamp = Column(DateTime, nullable=True)
    status = Column(String(64), default="awaiting_consent")  # awaiting_consent, pending_issuer, confirmed, rejected, unanswered
    request_note = Column(Text, default="")
    issuer_response = Column(Text, default="")
    share_with_recruiters = Column(Boolean, default=False)
    reviewer_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class ReviewCase(Base):
    __tablename__ = "review_cases"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    evidence_id = Column(Integer, ForeignKey("evidence_records.id", ondelete="CASCADE"), nullable=True)
    certificate_id = Column(Integer, ForeignKey("certificates.id", ondelete="CASCADE"), nullable=True)
    case_type = Column(String(64), default="evidence_review")  # evidence_review, suspicious_activity, certificate_review
    status = Column(String(64), default="pending", index=True)  # pending, approved, rejected, more_evidence_requested
    priority = Column(String(32), default="medium")  # high, medium, low
    risk_score = Column(Float, default=0.0)
    reason = Column(Text, default="")
    agent_findings = Column(JSON, default=dict)
    reviewer_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_comment = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class CertificateVerificationRequest(Base):
    __tablename__ = "certificate_verification_requests"

    id = Column(Integer, primary_key=True, index=True)
    review_case_id = Column(Integer, ForeignKey("review_cases.id", ondelete="CASCADE"), nullable=True, index=True)
    certificate_id = Column(Integer, ForeignKey("certificates.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    request_message = Column(Text, nullable=False)
    status = Column(String(32), default="pending", index=True)  # pending, verified, rejected, needs_more_info
    admin_comment = Column(Text, default="")
    decided_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class ProofCard(Base):
    __tablename__ = "proof_cards"

    id = Column(Integer, primary_key=True, index=True)
    proof_id = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    skills = Column(JSON, default=list)
    work_summaries = Column(JSON, default=list)
    contributions = Column(JSON, default=list)
    sources = Column(JSON, default=list)
    certificate_refs = Column(JSON, default=list)
    evidence_ids = Column(JSON, default=list)
    verification_status = Column(String(64), default="VERIFIED")
    authenticity_pct = Column(Float, default=0.0)
    is_synthetic = Column(Boolean, default=False)
    limitations = Column(JSON, default=list)
    canonical_payload = Column(JSON, default=dict)
    sha256_hash = Column(String(64), nullable=False)
    signature_b64 = Column(Text, nullable=False)
    key_id = Column(String(128), nullable=False)
    status = Column(String(32), default="active")  # active, revoked
    issued_at = Column(DateTime, default=utcnow)
    expires_at = Column(DateTime, nullable=True)


class EmployerShare(Base):
    __tablename__ = "employer_shares"

    id = Column(Integer, primary_key=True, index=True)
    proof_card_id = Column(Integer, ForeignKey("proof_cards.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    employer_name = Column(String(255), nullable=False)
    employer_email = Column(String(255), default="")
    share_token = Column(String(128), unique=True, index=True, nullable=False)
    reveal_name = Column(Boolean, default=False)
    reveal_college = Column(Boolean, default=False)
    reveal_email = Column(Boolean, default=False)
    reveal_photo = Column(Boolean, default=False)
    reveal_skills = Column(Boolean, default=True)
    reveal_learning_history = Column(Boolean, default=True)
    reveal_project_summaries = Column(Boolean, default=True)
    reveal_duration = Column(Boolean, default=False)
    reveal_certificates = Column(Boolean, default=True)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class DisclosureAuditLog(Base):
    __tablename__ = "disclosure_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    proof_card_id = Column(Integer, ForeignKey("proof_cards.id", ondelete="CASCADE"), nullable=False)
    employer_share_id = Column(Integer, ForeignKey("employer_shares.id", ondelete="SET NULL"), nullable=True)
    employer_name = Column(String(255), default="Public QR Viewer")
    action = Column(String(128), nullable=False)
    fields_disclosed = Column(JSON, default=list)
    actor_role = Column(String(64), default="system")
    created_at = Column(DateTime, default=utcnow)


class AccessRequest(Base):
    __tablename__ = "access_requests"

    id = Column(Integer, primary_key=True, index=True)
    proof_card_id = Column(Integer, ForeignKey("proof_cards.id", ondelete="CASCADE"), nullable=False)
    employer_name = Column(String(255), nullable=False)
    employer_email = Column(String(255), default="")
    requested_fields = Column(JSON, default=list)
    reason = Column(Text, default="")
    status = Column(String(32), default="pending")  # pending, approved, denied
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class VerificationPolicy(Base):
    __tablename__ = "verification_policies"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(128), unique=True, index=True, nullable=False)
    label = Column(String(255), nullable=False)
    description = Column(Text, default="")
    value = Column(JSON, default=dict)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class SyntheticLabRun(Base):
    __tablename__ = "synthetic_lab_runs"

    id = Column(Integer, primary_key=True, index=True)
    scenario = Column(String(64), nullable=False, index=True)  # genuine_worker, padded_profile, scripted_fake
    persona_label = Column(String(128), nullable=False)
    ground_truth = Column(String(64), nullable=False)
    records_count = Column(Integer, default=0)
    final_decision = Column(String(64), nullable=False)
    expected_decision = Column(String(64), nullable=False)
    matched_expectation = Column(Boolean, default=False)
    confidence_score = Column(Float, default=0.0)
    risk_score = Column(Float, default=0.0)
    processing_ms = Column(Float, default=0.0)
    agent_findings = Column(JSON, default=dict)
    raw_logs = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow)


class VerificationMetricEvent(Base):
    __tablename__ = "verification_metric_events"

    id = Column(Integer, primary_key=True, index=True)
    proof_id = Column(String(64), index=True, default="")
    result = Column(String(32), nullable=False)  # AUTHENTIC, TAMPERED, UNVERIFIABLE
    verification_ms = Column(Float, default=0.0)
    fields_disclosed_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)
