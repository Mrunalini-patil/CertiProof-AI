import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
for p in (str(ROOT), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi.testclient import TestClient

from app.agents.decision_engine import decision_engine
from app.config import settings
from app.database import Base, SessionLocal, get_db, init_db
from app.main import app, get_current_user
from app.models import (
    Certificate,
    CertificateVerificationRequest,
    EvidenceRecord,
    ProofCard,
    ReviewCase,
    SyntheticLabRun,
    User,
)
from app.security import key_manager
from app.seed import seed_database
from app.services import build_proof_card_for_user
from synthetic_evidence_generator import generate_scenario


def _fresh_client() -> TestClient:
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, force_reset=True)
    finally:
        db.close()
    return TestClient(app)


def test_seeded_accounts_use_configured_demo_password(monkeypatch):
    monkeypatch.setattr(settings, "demo_password", "deployment-only-secret")
    with _fresh_client() as client:
        accepted = client.post(
            "/api/auth/login",
            json={"email": "admin@demo.certiproof.in", "password": "deployment-only-secret"},
        )
        rejected = client.post(
            "/api/auth/login",
            json={"email": "admin@demo.certiproof.in", "password": "demo1234"},
        )

    assert accepted.status_code == 200
    assert rejected.status_code == 401


def test_reviewer_candidate_overview_includes_evidence_and_card_integrity(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'reviewer-overview.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    db = test_session()
    reviewer = User(
        email="reviewer@test.local",
        full_name="Test Reviewer",
        role="reviewer",
        password_hash="",
        password_salt="",
    )
    aarav = User(
        email="aarav@test.local",
        full_name="Aarav Test",
        role="candidate",
        password_hash="",
        password_salt="",
    )
    riya = User(
        email="riya@test.local",
        full_name="Riya Test",
        role="candidate",
        password_hash="",
        password_salt="",
        persona_tag="suspicious",
    )
    nitin = User(
        email="nitin@test.local",
        full_name="Nitin Test",
        role="candidate",
        password_hash="",
        password_salt="",
    )
    db.add_all([reviewer, aarav, riya, nitin])
    db.flush()
    now = datetime.now(timezone.utc)
    db.add_all([
        EvidenceRecord(
            user_id=aarav.id,
            source="TEST",
            source_provenance="test",
            session_id="aarav-session",
            title="Verified session",
            started_at=now,
            ended_at=now + timedelta(minutes=30),
            status="VERIFIED",
            confidence_score=95,
        ),
        EvidenceRecord(
            user_id=aarav.id,
            source="TEST",
            source_provenance="test",
            session_id="aarav-second-session",
            title="Second verified session",
            started_at=now + timedelta(days=1),
            ended_at=now + timedelta(days=1, minutes=30),
            status="VERIFIED",
            confidence_score=90,
        ),
        EvidenceRecord(
            user_id=riya.id,
            source="TEST",
            source_provenance="test",
            session_id="riya-session",
            title="Flagged session",
            started_at=now,
            ended_at=now + timedelta(minutes=30),
            status="FLAGGED",
            confidence_score=20,
            fraud_result={"risk_score": 90},
        ),
        EvidenceRecord(
            user_id=nitin.id,
            source="TEST",
            source_provenance="test",
            session_id="nitin-verified-session",
            title="Verified session",
            started_at=now,
            ended_at=now + timedelta(minutes=30),
            status="VERIFIED",
            confidence_score=80,
        ),
        EvidenceRecord(
            user_id=nitin.id,
            source="TEST",
            source_provenance="test",
            session_id="nitin-review-session",
            title="Pending session",
            started_at=now,
            ended_at=now + timedelta(minutes=30),
            status="NEEDS_HUMAN_REVIEW",
            confidence_score=60,
        ),
    ])
    db.commit()
    aarav_card = build_proof_card_for_user(db, aarav, proof_id="CP-TEST-AARAV-01")
    nitin_card = build_proof_card_for_user(db, nitin, proof_id="CP-TEST-NITIN-01")
    riya_evidence = db.query(EvidenceRecord).filter(EvidenceRecord.user_id == riya.id).first()
    riya_case = ReviewCase(
        user_id=riya.id,
        evidence_id=riya_evidence.id,
        case_type="suspicious_activity",
        reason="Test case for synthetic tamper demo.",
    )
    nitin_review_evidence = db.query(EvidenceRecord).filter(
        EvidenceRecord.user_id == nitin.id,
        EvidenceRecord.status == "NEEDS_HUMAN_REVIEW",
    ).first()
    nitin_case = ReviewCase(
        user_id=nitin.id,
        evidence_id=nitin_review_evidence.id,
        case_type="evidence_review",
        reason="Test case for pending evidence.",
    )
    db.add_all([riya_case, nitin_case])
    db.commit()
    riya_case_id = riya_case.id
    nitin_case_id = nitin_case.id
    riya_evidence_id = riya_evidence.id
    aarav_evidence_id = db.query(EvidenceRecord).filter(
        EvidenceRecord.user_id == aarav.id
    ).order_by(EvidenceRecord.id).first().id
    db.close()

    def override_get_db():
        session = test_session()
        try:
            yield session
        finally:
            session.close()

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: reviewer
    try:
        test_client = TestClient(app)
        response = test_client.get("/api/reviewer/candidates")
        review_cases_response = test_client.get("/api/reviews")
        verify_card_response = test_client.get("/api/verify/CP-TEST-NITIN-01")
        demo_response = test_client.post(f"/api/reviews/{riya_case_id}/tamper-demo")
        riya_status_response = test_client.put(
            f"/api/reviewer/evidence/{riya_evidence_id}/status",
            json={"status": "VERIFIED", "comment": "Review approved."},
        )
        aarav_status_response = test_client.put(
            f"/api/reviewer/evidence/{aarav_evidence_id}/status",
            json={"status": "NEEDS_HUMAN_REVIEW", "comment": "Requesting review."},
        )
        nitin_decision_response = test_client.post(
            f"/api/reviews/{nitin_case_id}/decide",
            json={"decision": "approved", "comment": "Verified after review."},
        )
        updated_overview_response = test_client.get("/api/reviewer/candidates")
        with test_session() as inspection:
            persisted_old_card_status = inspection.query(ProofCard).filter(
                ProofCard.id == aarav_card.id
            ).one().status
            persisted_old_nitin_card_status = inspection.query(ProofCard).filter(
                ProofCard.id == nitin_card.id
            ).one().status
            riya_persisted_status = inspection.query(EvidenceRecord).filter(
                EvidenceRecord.id == riya_evidence_id
            ).one().status
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
        engine.dispose()

    assert response.status_code == 200
    assert review_cases_response.status_code == 200
    assert "suspicious" in {
        review_case["candidate_persona_tag"]
        for review_case in review_cases_response.json()
    }
    candidates = {candidate["email"]: candidate for candidate in response.json()}
    assert candidates["riya@test.local"]["evidence_status_counts"] == {"FLAGGED": 1}
    assert candidates["riya@test.local"]["cards"] == []
    aarav_card = candidates["aarav@test.local"]["cards"][0]
    assert aarav_card["proof_id"] == "CP-TEST-AARAV-01"
    assert aarav_card["integrity_result"] == "AUTHENTIC"
    nitin_summary = candidates["nitin@test.local"]
    assert nitin_summary["evidence_status_counts"] == {"VERIFIED": 1, "NEEDS_HUMAN_REVIEW": 1}
    assert nitin_summary["cards"][0]["verification_status"] == "NEEDS_HUMAN_REVIEW"
    assert nitin_summary["cards"][0]["evidence_status_summary"] == {
        "VERIFIED": 1,
        "NEEDS_HUMAN_REVIEW": 1,
    }
    assert key_manager.verify_payload(
        nitin_card.canonical_payload,
        nitin_card.sha256_hash,
        nitin_card.signature_b64,
    )["result"] == "AUTHENTIC"
    assert verify_card_response.status_code == 200
    assert verify_card_response.json()["integrity"]["result"] == "AUTHENTIC"
    assert verify_card_response.json()["card"]["evidence_status_summary"] == {
        "VERIFIED": 1,
        "NEEDS_HUMAN_REVIEW": 1,
    }
    assert demo_response.status_code == 200
    assert demo_response.json()["is_synthetic_demo"] is True
    assert demo_response.json()["result"] == "TAMPERED"
    assert demo_response.json()["stored_record_modified"] is False
    assert riya_status_response.status_code == 200
    assert riya_status_response.json()["proof_id"]
    assert aarav_status_response.status_code == 200
    assert aarav_status_response.json()["proof_id"], aarav_status_response.json()
    assert nitin_decision_response.status_code == 200
    assert nitin_decision_response.json()["proof_id"]
    assert persisted_old_card_status == "revoked"
    assert persisted_old_nitin_card_status == "revoked"
    updated_candidates = {
        candidate["email"]: candidate for candidate in updated_overview_response.json()
    }
    riya_updated = updated_candidates["riya@test.local"]
    assert riya_updated["evidence_status_counts"] == {"VERIFIED": 1}
    assert riya_updated["cards"][0]["verification_status"] == "VERIFIED"
    assert riya_updated["cards"][0]["integrity_result"] == "AUTHENTIC"
    aarav_updated = updated_candidates["aarav@test.local"]
    active_aarav_card = next(
        card for card in aarav_updated["cards"] if card["card_status"] == "ACTIVE"
    )
    assert active_aarav_card["verification_status"] == "NEEDS_HUMAN_REVIEW"
    assert active_aarav_card["integrity_result"] == "AUTHENTIC"
    nitin_updated = updated_candidates["nitin@test.local"]
    assert nitin_updated["evidence_status_counts"] == {"VERIFIED": 2}
    active_nitin_card = next(
        card for card in nitin_updated["cards"] if card["card_status"] == "ACTIVE"
    )
    assert active_nitin_card["verification_status"] == "VERIFIED"
    assert active_nitin_card["integrity_result"] == "AUTHENTIC"
    assert riya_persisted_status == "VERIFIED"


def test_admin_yearly_story_aggregates_candidate_activity_but_candidate_story_stays_private(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'yearly-story.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    db = test_session()
    admin = User(
        email="admin@test.local",
        full_name="Test Admin",
        role="admin",
        password_hash="",
        password_salt="",
    )
    aarav = User(
        email="aarav@test.local",
        full_name="Aarav Test",
        role="candidate",
        password_hash="",
        password_salt="",
    )
    nitin = User(
        email="nitin@test.local",
        full_name="Nitin Test",
        role="candidate",
        password_hash="",
        password_salt="",
    )
    db.add_all([admin, aarav, nitin])
    db.flush()
    now = datetime.now(timezone.utc)
    for candidate, count, status in (
        (aarav, 6, "VERIFIED"),
        (nitin, 2, "VERIFIED"),
        (nitin, 1, "NEEDS_HUMAN_REVIEW"),
    ):
        for index in range(count):
            db.add(EvidenceRecord(
                user_id=candidate.id,
                source="TEST",
                source_provenance="test",
                session_id=f"{candidate.email}-{status}-{index}",
                title="Test session",
                started_at=now,
                ended_at=now + timedelta(minutes=30),
                status=status,
                confidence_score=90,
            ))
    db.commit()
    db.close()

    def override_get_db():
        session = test_session()
        try:
            yield session
        finally:
            session.close()

    current_user = [admin]
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: current_user[0]
    try:
        client = TestClient(app)
        admin_story = client.get("/api/story/me")
        current_user[0] = aarav
        candidate_story = client.get("/api/story/me")
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
        engine.dispose()

    assert admin_story.status_code == 200
    admin_data = admin_story.json()
    assert admin_data["is_platform_summary"] is True
    assert admin_data["verified_sessions"] == 8
    assert admin_data["total_sessions"] == 9
    assert admin_data["needs_review"] == 1
    assert admin_data["candidate_breakdown"] == [
        {"candidate": "Aarav Test", "verified_sessions": 6, "total_sessions": 6, "needs_review": 0},
        {"candidate": "Nitin Test", "verified_sessions": 2, "total_sessions": 3, "needs_review": 1},
    ]
    assert candidate_story.status_code == 200
    candidate_data = candidate_story.json()
    assert candidate_data["is_platform_summary"] is False
    assert candidate_data["verified_sessions"] == 6
    assert candidate_data["total_sessions"] == 6


def test_reviewer_can_request_admin_certificate_verification_and_candidate_sees_decision(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'certificate-review.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir()
    certificate_path = uploads_dir / "candidate-certificate.txt"
    certificate_path.write_text("Candidate: Aarav Test\nIssuer: Test University\n", encoding="utf-8")
    previous_uploads_dir = settings.uploads_dir
    settings.uploads_dir = str(uploads_dir)

    db = test_session()
    admin = User(
        email="admin@test.local",
        full_name="Test Admin",
        role="admin",
        password_hash="",
        password_salt="",
    )
    reviewer = User(
        email="reviewer@test.local",
        full_name="Test Reviewer",
        role="reviewer",
        password_hash="",
        password_salt="",
    )
    candidate = User(
        email="candidate@test.local",
        full_name="Aarav Test",
        role="candidate",
        password_hash="",
        password_salt="",
    )
    other_candidate = User(
        email="other@test.local",
        full_name="Other Candidate",
        role="candidate",
        password_hash="",
        password_salt="",
    )
    db.add_all([admin, reviewer, candidate, other_candidate])
    db.flush()
    certificate = Certificate(
        user_id=candidate.id,
        filename=certificate_path.name,
        stored_path=str(certificate_path),
        content_type="text/plain",
        extracted_text="Candidate: Aarav Test\nIssuer: Test University\n",
        issuer="Test University",
        candidate_name="Aarav Test",
        course_title="Software Engineering",
        status="NEEDS_HUMAN_REVIEW",
        issuer_verification_status="unverified",
    )
    db.add(certificate)
    db.flush()
    case = ReviewCase(
        user_id=candidate.id,
        certificate_id=certificate.id,
        case_type="certificate_review",
        reason="Certificate requires manual review.",
    )
    db.add(case)
    db.commit()
    case_id = case.id
    other_certificate = Certificate(
        user_id=other_candidate.id,
        filename="other-certificate.txt",
        extracted_text="Candidate: Other Candidate\n",
        candidate_name="Other Candidate",
        course_title="Network Security",
        status="NEEDS_HUMAN_REVIEW",
        issuer_verification_status="unverified",
    )
    db.add(other_certificate)
    db.commit()
    other_certificate_id = other_certificate.id
    db.close()

    def override_get_db():
        session = test_session()
        try:
            yield session
        finally:
            session.close()

    current_user = [reviewer]
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: current_user[0]
    try:
        client = TestClient(app)
        reviewer_approval = client.post(
            f"/api/reviews/{case_id}/decide",
            json={"decision": "approved", "comment": "Reviewing certificate."},
        )
        request_response = client.post(
            f"/api/reviews/{case_id}/request-admin-verification",
            json={"message": "Please verify the issuer and certificate ID."},
        )
        reviewer_case = client.get("/api/reviews").json()[0]

        current_user[0] = admin
        admin_requests_response = client.get("/api/admin/certificate-verification-requests")
        certificate_file_response = client.get(f"/api/certificates/{certificate.id}/file")
        admin_decision = client.put(
            f"/api/admin/certificate-verification-requests/{request_response.json()['request_id']}",
            json={"decision": "verified", "comment": "Reviewed the uploaded credential details."},
        )
        direct_admin_decision = client.put(
            f"/api/admin/certificates/{other_certificate_id}/review",
            json={"decision": "verified", "comment": "Verified the candidate's uploaded details."},
        )

        current_user[0] = candidate
        candidate_certificates = client.get("/api/certificates").json()
        own_file_response = client.get(f"/api/certificates/{certificate.id}/file")

        current_user[0] = other_candidate
        other_candidate_file_response = client.get(f"/api/certificates/{certificate.id}/file")
        other_candidate_certificates = client.get("/api/certificates").json()
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
        settings.uploads_dir = previous_uploads_dir
        engine.dispose()

    assert reviewer_approval.status_code == 403
    assert request_response.status_code == 200
    assert reviewer_case["admin_verification_request"]["status"] == "pending"
    assert reviewer_case["admin_verification_request"]["message"] == "Please verify the issuer and certificate ID."
    assert admin_requests_response.status_code == 200
    admin_request = admin_requests_response.json()[0]
    assert admin_request["candidate_name"] == "Aarav Test"
    assert admin_request["certificate"]["extracted_text"].startswith("Candidate: Aarav Test")
    assert certificate_file_response.status_code == 200
    assert admin_decision.status_code == 200
    assert admin_decision.json()["certificate_status"] == "VERIFIED"
    assert admin_decision.json()["issuer_verification_status"] == "unverified"
    assert direct_admin_decision.status_code == 200
    assert direct_admin_decision.json()["certificate_status"] == "VERIFIED"
    assert candidate_certificates[0]["status"] == "VERIFIED"
    assert candidate_certificates[0]["admin_review"]["status"] == "verified"
    assert candidate_certificates[0]["admin_review"]["comment"] == "Reviewed the uploaded credential details."
    assert own_file_response.status_code == 200
    assert other_candidate_file_response.status_code == 404
    assert other_candidate_certificates[0]["admin_review"]["status"] == "verified"


def test_admin_can_see_all_candidate_proof_cards():
    client = _fresh_client()
    admin_token = _login(client, "admin@demo.certiproof.in")
    response = client.get("/api/cards", headers={"Authorization": f"Bearer {admin_token}"})

    assert response.status_code == 200
    cards = response.json()
    assert {card["proof_id"] for card in cards} == {
        "CP-2027-AARAV-01",
        "CP-2027-NITIN-01",
    }
    assert {card["identity"]["name"] for card in cards} == {
        "Aarav Sharma",
        "Nitin Bhardhawj",
    }


def test_admin_rings_connections_lists_candidate_sources_and_live_state():
    client = _fresh_client()
    admin_token = _login(client, "admin@demo.certiproof.in")
    reviewer_token = _login(client, "reviewer@demo.certiproof.in")

    response = client.get(
        "/api/rings/connections",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    reviewer_response = client.get(
        "/api/rings/connections",
        headers={"Authorization": f"Bearer {reviewer_token}"},
    )

    assert response.status_code == 200
    connections = response.json()
    assert {connection["candidate_name"] for connection in connections} == {
        "Aarav Sharma",
        "Riya Sharma",
        "Nitin Bhardhawj",
    }
    assert all(connection["sessions_recorded"] >= 0 for connection in connections)
    assert all(connection["live_connected"] is False for connection in connections)
    assert all(connection["mode"] == "demo" for connection in connections)
    assert reviewer_response.status_code == 403


def test_seed_database_backfills_lab_history_for_existing_install(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'existing-lab-history.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    db = test_session()
    existing_admin = User(
        email="admin@test.local",
        full_name="Existing Admin",
        role="admin",
        password_hash="",
        password_salt="",
    )
    db.add(existing_admin)
    db.commit()

    seed_database(db)
    initial_count = db.query(SyntheticLabRun).count()
    seed_database(db)
    final_count = db.query(SyntheticLabRun).count()
    scenario_counts = {
        scenario: db.query(SyntheticLabRun).filter(SyntheticLabRun.scenario == scenario).count()
        for scenario in ("genuine_worker", "padded_profile", "scripted_fake")
    }
    db.close()
    engine.dispose()

    assert initial_count == 6
    assert final_count == initial_count
    assert scenario_counts == {
        "genuine_worker": 2,
        "padded_profile": 2,
        "scripted_fake": 2,
    }


def test_verification_test_lab_is_admin_only():
    client = _fresh_client()
    candidate_token = _login(client, "aarav@demo.certiproof.in")
    admin_token = _login(client, "admin@demo.certiproof.in")

    for path in ("/api/lab/scenarios", "/api/lab/runs"):
        response = client.get(path, headers={"Authorization": f"Bearer {candidate_token}"})
        assert response.status_code == 403

    response = client.post(
        "/api/lab/run/genuine_worker",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert response.status_code == 403

    response = client.get("/api/lab/scenarios", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200


def _login(client: TestClient, email: str, password: str = "demo1234") -> str:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_aarav_nptel_verification_syncs_admin_candidate_and_proof_card_status():
    client = _fresh_client()
    db = SessionLocal()
    try:
        aarav = db.query(User).filter(User.email == "aarav@demo.certiproof.in").one()
        admin = db.query(User).filter(User.email == "admin@demo.certiproof.in").one()
        certificate = db.query(Certificate).filter(
            Certificate.user_id == aarav.id,
            Certificate.certificate_id_code == "NPTEL26-CS-4418",
        ).one()
        card = db.query(ProofCard).filter(ProofCard.proof_id == "CP-2027-AARAV-01").one()
        certificate.status = "NEEDS_HUMAN_REVIEW"

        review_case = ReviewCase(
            user_id=aarav.id,
            certificate_id=certificate.id,
            case_type="certificate_review",
            status="pending",
        )
        db.add(review_case)
        db.flush()
        verification_request = CertificateVerificationRequest(
            review_case_id=review_case.id,
            certificate_id=certificate.id,
            candidate_id=aarav.id,
            request_message="Please verify the NPTEL certificate.",
        )
        db.add(verification_request)
        db.flush()
        request_id = verification_request.id

        def needs_review(refs):
            return [
                {**ref, "status": "NEEDS_HUMAN_REVIEW"}
                if isinstance(ref, dict) and ref.get("certificate_id_code") == "NPTEL26-CS-4418"
                else ref
                for ref in refs
            ]

        card.certificate_refs = needs_review(card.certificate_refs or [])
        payload = dict(card.canonical_payload)
        payload["certificate_refs"] = needs_review(payload.get("certificate_refs") or [])
        payload["key_id"] = key_manager.key_id
        card.canonical_payload = payload
        card.sha256_hash, card.signature_b64 = key_manager.sign_payload(payload)
        card.key_id = key_manager.key_id
        db.commit()

        seed_database(db, force_reset=False)
    finally:
        db.close()

    with client:
        candidate_token = _login(client, "aarav@demo.certiproof.in")
        admin_token = _login(client, "admin@demo.certiproof.in")
        candidate_certificates = client.get(
            "/api/certificates",
            headers={"Authorization": f"Bearer {candidate_token}"},
        ).json()
        admin_certificates = client.get(
            "/api/certificates",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        admin_requests = client.get(
            "/api/admin/certificate-verification-requests",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        reviews = client.get(
            "/api/reviews",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        verified_card = client.get("/api/verify/CP-2027-AARAV-01").json()

    candidate_certificate = next(
        cert for cert in candidate_certificates
        if cert["certificate_id_code"] == "NPTEL26-CS-4418"
    )
    admin_certificate = next(
        cert for cert in admin_certificates
        if cert["certificate_id_code"] == "NPTEL26-CS-4418"
    )
    admin_request = next(request for request in admin_requests if request["id"] == request_id)
    certificate_review = next(
        review for review in reviews
        if review["certificate"]
        and review["certificate"]["certificate_id_code"] == "NPTEL26-CS-4418"
    )

    assert candidate_certificate["status"] == "VERIFIED"
    assert candidate_certificate["admin_review"]["status"] == "verified"
    assert admin_certificate["status"] == "VERIFIED"
    assert admin_request["status"] == "verified"
    assert admin_request["certificate"]["status"] == "VERIFIED"
    assert certificate_review["status"] == "approved"
    assert verified_card["integrity"]["result"] == "AUTHENTIC"
    card_reference = next(
        ref for ref in verified_card["card"]["certificate_refs"]
        if ref["certificate_id_code"] == "NPTEL26-CS-4418"
    )
    assert card_reference["status"] == "VERIFIED"


def test_crypto_verification_and_tamper_detection():
    client = _fresh_client()

    # 1. Genuine card verifies AUTHENTIC
    r = client.get("/api/verify/CP-2027-AARAV-01")
    assert r.status_code == 200
    data = r.json()
    assert data["integrity"]["result"] == "AUTHENTIC"
    assert data["integrity"]["hash_matches"] is True
    assert data["integrity"]["signature_valid"] is True

    # 2. Tamper one signed field -> TAMPERED
    sample = client.get("/api/verify/CP-2027-AARAV-01/tamper-sample").json()
    tampered = client.post(
        "/api/verify/tamper-check",
        json={
            "proof_id": sample["proof_id"],
            "payload": sample["altered_payload"],
            "expected_sha256": sample["expected_sha256"],
            "signature_b64": sample["signature_b64"],
        },
    )
    assert tampered.status_code == 200
    tres = tampered.json()
    assert tres["result"] == "TAMPERED"
    assert tres["hash_matches"] is False
    assert tres["signature_valid"] is False
    assert "skills" in tres["changed_fields"]

    # 3. Unknown proof ID -> UNVERIFIABLE
    missing = client.get("/api/verify/DOES-NOT-EXIST-999").json()
    assert missing["integrity"]["result"] == "UNVERIFIABLE"


def test_fraud_detection_all_synthetic_personas():
    gen = generate_scenario("genuine_worker", seed=42)["records"]
    for rec in gen:
        res = decision_engine.evaluate_session(rec, peer_sessions=gen)
        assert res["status"] == "VERIFIED", f"Expected genuine VERIFIED, got {res}"

    pad = generate_scenario("padded_profile", seed=42)["records"]
    pad_statuses = [decision_engine.evaluate_session(rec, peer_sessions=pad)["status"] for rec in pad]
    assert all(s in ("FLAGGED", "NEEDS_HUMAN_REVIEW") for s in pad_statuses)

    scr = generate_scenario("scripted_fake", seed=42)["records"]
    scr_statuses = [decision_engine.evaluate_session(rec, peer_sessions=scr)["status"] for rec in scr]
    assert all(s == "FLAGGED" for s in scr_statuses)

    # Nuance check: a long active session with strong outcomes is NOT blindly flagged!
    long_active = {
        "session_id": "LONG-GEN-01",
        "title": "Deep Architecture Refactor",
        "summary": "Completed full database schema migration with passing integration tests.",
        "activity_type": "workflow_built",
        "project_name": "Core Platform",
        "skills": ["Python", "SQL"],
        "duration_minutes": 420,
        "started_at": "2026-12-20T09:00:00+00:00",
        "ended_at": "2026-12-20T16:00:00+00:00",
        "tasks_completed": 5,
        "problems_solved": 3,
        "outcomes": ["migration_v2.sql merged", "32 integration tests passing"],
        "interaction_intervals_sec": [42, 85, 63, 120, 91, 55, 134, 71],
        "idle_ratio": 0.14,
        "paste_ratio": 0.08,
        "git_commits": 6,
    }
    res_long = decision_engine.evaluate_session(long_active)
    assert res_long["status"] == "VERIFIED"


def test_selective_disclosure_employer_isolation_and_rbac():
    client = _fresh_client()
    aarav_tok = _login(client, "aarav@demo.certiproof.in")
    headers = {"Authorization": f"Bearer {aarav_tok}"}

    # Public default hides name, college, email
    pub = client.get("/api/verify/CP-2027-AARAV-01").json()["card"]
    assert "Aarav Sharma" not in pub["identity"]["name"]
    assert "Pune Institute" not in pub["identity"]["college"]
    assert "aarav@demo" not in pub["identity"]["email"]

    # Reveal name ONLY to Employer A
    shares = client.get("/api/shares", headers=headers).json()
    share_a = next(s for s in shares if "Employer A" in s["employer_name"])
    share_b = next(s for s in shares if "Employer B" in s["employer_name"])

    upd = client.put(f"/api/shares/{share_a['id']}", json={"reveal_name": True}, headers=headers)
    assert upd.status_code == 200

    # Employer A sees name; Employer B MUST NOT
    view_a = client.get(f"/api/verify/CP-2027-AARAV-01?token={share_a['share_token']}").json()["card"]
    view_b = client.get(f"/api/verify/CP-2027-AARAV-01?token={share_b['share_token']}").json()["card"]
    assert view_a["identity"]["name"] == "Aarav Sharma"
    assert view_b["identity"]["name"] != "Aarav Sharma"

    # Candidate cannot call reviewer endpoints
    assert client.get("/api/reviews", headers=headers).status_code == 403
    # Candidate cannot call admin endpoints
    assert client.get("/api/admin/overview", headers=headers).status_code == 403

    # Revoke Employer A token -> falls back to anonymous
    client.put(f"/api/shares/{share_a['id']}", json={"revoked": True}, headers=headers)
    after_revoke = client.get(f"/api/verify/CP-2027-AARAV-01?token={share_a['share_token']}").json()
    assert after_revoke["card"]["identity"]["name"] != "Aarav Sharma"
    assert after_revoke["token_warning"] is not None


def test_escalation_consent_gate_and_suspicious_card_block():
    client = _fresh_client()
    riya_tok = _login(client, "riya@demo.certiproof.in")
    nitin_tok = _login(client, "nitin@demo.certiproof.in")
    rev_tok = _login(client, "reviewer@demo.certiproof.in")

    # Riya cannot automatically generate a verified Proof Card from flagged evidence
    r_card = client.post(
        "/api/cards/generate",
        json={"title": "Attempted Fake Card"},
        headers={"Authorization": f"Bearer {riya_tok}"},
    )
    assert r_card.status_code == 400

    # Reviewer cannot record issuer response before Nitin gives consent
    escs = client.get("/api/escalations", headers={"Authorization": f"Bearer {nitin_tok}"}).json()
    esc_id = escs[0]["id"]
    blocked = client.post(
        f"/api/escalations/{esc_id}/record-response",
        json={"status": "confirmed", "issuer_response": "Premature check"},
        headers={"Authorization": f"Bearer {rev_tok}"},
    )
    assert blocked.status_code == 403

    # Nitin grants consent -> reviewer may record response
    consent = client.post(
        f"/api/escalations/{esc_id}/consent",
        json={"consented": True, "note": "I approve contacting IBM SkillsBuild."},
        headers={"Authorization": f"Bearer {nitin_tok}"},
    )
    assert consent.status_code == 200
    ok_resp = client.post(
        f"/api/escalations/{esc_id}/record-response",
        json={"status": "confirmed", "issuer_response": "Demo confirmation logged."},
        headers={"Authorization": f"Bearer {rev_tok}"},
    )
    assert ok_resp.status_code == 200


def test_skill_search_excludes_college_and_multilingual_summaries():
    client = _fresh_client()
    search = client.get("/api/search/candidates?skill=Python").json()
    assert search["count"] >= 1
    assert "college" not in str(search["results"][0]).lower() or "excluded from search" in str(search["results"][0]["college_policy"]).lower()

    initially_shared = client.get("/api/search/candidates").json()
    assert "CP-2027-NITIN-01" not in {
        card["proof_id"] for card in initially_shared["results"]
    }

    nitin_token = _login(client, "nitin@demo.certiproof.in")
    consent_response = client.put(
        "/api/consent",
        json={"recruiter_sharing_enabled": True, "discoverable_by_skill": True},
        headers={"Authorization": f"Bearer {nitin_token}"},
    )
    assert consent_response.status_code == 200

    shared = client.get("/api/search/candidates").json()
    nitin_card = next(
        card for card in shared["results"] if card["proof_id"] == "CP-2027-NITIN-01"
    )
    assert nitin_card["verification_status"] == "NEEDS_HUMAN_REVIEW"
    assert nitin_card["integrity_result"] == "AUTHENTIC"
    assert nitin_card["evidence_status_summary"] == {
        "VERIFIED": 1,
        "NEEDS_HUMAN_REVIEW": 1,
    }

    review_filter = client.get(
        "/api/search/candidates?status=NEEDS_HUMAN_REVIEW"
    ).json()
    assert [card["proof_id"] for card in review_filter["results"]] == [
        "CP-2027-NITIN-01"
    ]
    assert client.get("/api/search/candidates?status=TAMPERED").status_code == 400

    for lang in ("en", "mr", "hi"):
        s = client.get(f"/api/summaries/CP-2027-AARAV-01?lang={lang}").json()
        assert s["language"] == lang
        assert len(s["demonstrated"]) > 15
