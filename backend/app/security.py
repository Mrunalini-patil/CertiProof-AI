import base64
import hashlib
import hmac
import io
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

import qrcode
import qrcode.image.svg
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .config import settings


def hash_password(password: str, salt: str | None = None) -> Tuple[str, str]:
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return digest.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    computed, _ = hash_password(password, salt)
    return hmac.compare_digest(computed, stored_hash)


def create_access_token() -> Tuple[str, str, datetime]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.token_ttl_hours)
    return raw_token, token_hash, expires_at


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def canonicalize_json(payload: Dict[str, Any]) -> str:
    """Deterministic canonical JSON serialization used for SHA-256 + Ed25519 signing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_canonical(payload: Dict[str, Any]) -> str:
    canonical = canonicalize_json(payload).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SigningKeyManager:
    """Manages persistent Ed25519 key pair for signing proof records."""

    def __init__(self, keys_dir: str, key_id: str):
        self.keys_dir = Path(keys_dir)
        self.keys_dir.mkdir(parents=True, exist_ok=True)
        self.key_id = key_id
        self.private_path = self.keys_dir / f"{key_id}_private.pem"
        self.public_path = self.keys_dir / f"{key_id}_public.pem"
        self._private_key: Ed25519PrivateKey | None = None
        self._public_key: Ed25519PublicKey | None = None
        self._ensure_keys()

    def _ensure_keys(self):
        if self.private_path.exists() and self.public_path.exists():
            priv_bytes = self.private_path.read_bytes()
            pub_bytes = self.public_path.read_bytes()
            self._private_key = serialization.load_pem_private_key(priv_bytes, password=None)
            self._public_key = serialization.load_pem_public_key(pub_bytes)
        else:
            self._private_key = Ed25519PrivateKey.generate()
            self._public_key = self._private_key.public_key()
            priv_pem = self._private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
            pub_pem = self._public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            self.private_path.write_bytes(priv_pem)
            try:
                os.chmod(self.private_path, 0o600)
            except OSError:
                pass
            self.public_path.write_bytes(pub_pem)

    def sign_payload(self, payload: Dict[str, Any]) -> Tuple[str, str]:
        canonical = canonicalize_json(payload).encode("utf-8")
        digest = hashlib.sha256(canonical).hexdigest()
        sig = self._private_key.sign(canonical)
        sig_b64 = base64.b64encode(sig).decode("ascii")
        return digest, sig_b64

    def verify_payload(self, payload: Dict[str, Any], expected_hash: str, sig_b64: str) -> Dict[str, Any]:
        canonical = canonicalize_json(payload).encode("utf-8")
        recomputed_hash = hashlib.sha256(canonical).hexdigest()
        hash_matches = hmac.compare_digest(recomputed_hash, expected_hash or "")
        sig_valid = False
        error = None
        try:
            sig_bytes = base64.b64decode(sig_b64.encode("ascii"))
            self._public_key.verify(sig_bytes, canonical)
            sig_valid = True
        except (InvalidSignature, ValueError, TypeError) as exc:
            error = str(exc) or "Invalid Ed25519 signature"

        if hash_matches and sig_valid:
            status = "AUTHENTIC"
        else:
            status = "TAMPERED"
        return {
            "result": status,
            "hash_matches": hash_matches,
            "signature_valid": sig_valid,
            "recomputed_sha256": recomputed_hash,
            "expected_sha256": expected_hash,
            "key_id": self.key_id,
            "key_status": "ACTIVE",
            "algorithm": "Ed25519 + SHA-256",
            "error": error,
        }

    def public_key_pem(self) -> str:
        return self.public_path.read_text(encoding="utf-8")

    def public_key_fingerprint(self) -> str:
        raw = self._public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return hashlib.sha256(raw).hexdigest()[:16].upper()


key_manager = SigningKeyManager(settings.signing_keys_dir, settings.active_key_id)


def generate_qr_png_bytes(url: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0A1628", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_qr_data_uri(url: str) -> str:
    raw = generate_qr_png_bytes(url)
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def generate_proof_card_pdf(card_view: Dict[str, Any], verify_url: str) -> bytes:
    """Builds a clean, crisp Proof-of-Work PDF Smart Card using ReportLab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    w, h = letter

    # Navy header banner
    c.setFillColor(colors.HexColor("#0A1628"))
    c.rect(0, h - 1.55 * inch, w, 1.55 * inch, stroke=0, fill=1)

    # Electric blue accent stripe
    c.setFillColor(colors.HexColor("#2563EB"))
    c.rect(0, h - 1.62 * inch, w, 0.07 * inch, stroke=0, fill=1)

    # Header text
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(0.6 * inch, h - 0.7 * inch, "CertiProof AI — Proof-of-Work Card")
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#BFDBFE"))
    c.drawString(
        0.6 * inch,
        h - 0.98 * inch,
        "Cryptographically Signed (Ed25519 + SHA-256) • Consent-Based • Privacy-First",
    )
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(colors.white)
    c.drawString(0.6 * inch, h - 1.3 * inch, f"PROOF ID: {card_view.get('proof_id', 'N/A')}")

    # Authenticity badge on top right
    pct = card_view.get("authenticity_pct", 0)
    status = card_view.get("verification_status", "VERIFIED")
    badge_color = "#10B981" if status == "VERIFIED" else ("#F59E0B" if "REVIEW" in status else "#EF4444")
    c.setFillColor(colors.HexColor(badge_color))
    c.roundRect(w - 2.3 * inch, h - 1.25 * inch, 1.7 * inch, 0.68 * inch, 8, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(w - 1.45 * inch, h - 0.87 * inch, f"{pct:.0f}%")
    c.setFont("Helvetica-Bold", 7.5)
    c.drawCentredString(w - 1.45 * inch, h - 1.12 * inch, f"AUTHENTICITY • {status[:10]}")

    y = h - 2.05 * inch

    # Candidate Identity Panel
    identity = card_view.get("identity", {})
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.roundRect(0.6 * inch, y - 0.95 * inch, 5.1 * inch, 1.05 * inch, 8, stroke=1, fill=1)
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.8 * inch, y - 0.2 * inch, "Candidate Profile (Selective Disclosure)")
    c.setFont("Helvetica", 9.5)
    c.drawString(0.8 * inch, y - 0.45 * inch, f"Name: {identity.get('name', 'Hidden by Candidate')}")
    c.drawString(0.8 * inch, y - 0.65 * inch, f"College: {identity.get('college', 'Hidden by Policy')}")
    c.drawString(0.8 * inch, y - 0.85 * inch, f"Email: {identity.get('email', 'Hidden by Candidate')}")

    # QR Code on right
    qr_png = generate_qr_png_bytes(verify_url)
    qr_reader = ImageReader(io.BytesIO(qr_png))
    c.drawImage(qr_reader, w - 2.25 * inch, y - 1.35 * inch, width=1.6 * inch, height=1.6 * inch)
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawCentredString(w - 1.45 * inch, y - 1.48 * inch, "Scan to verify in <60s")

    y -= 1.55 * inch

    status_summary = card_view.get("evidence_status_summary") or {}
    if status_summary:
        summary_text = " • ".join(
            f"{status.replace('_', ' ')}: {count}"
            for status, count in sorted(status_summary.items())
        )
        c.setFillColor(colors.HexColor("#334155"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(0.6 * inch, y, f"Evidence status summary: {summary_text}")
        y -= 0.28 * inch

    # Synthetic warning if applicable
    if card_view.get("is_synthetic"):
        c.setFillColor(colors.HexColor("#FEF3C7"))
        c.rect(0.6 * inch, y - 0.3 * inch, w - 1.2 * inch, 0.32 * inch, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#92400E"))
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(0.75 * inch, y - 0.19 * inch, "DEMONSTRATION DATA: Generated using synthetic / demo Rings adapter records.")
        y -= 0.5 * inch

    # Verified Skills
    c.setFillColor(colors.HexColor("#0A1628"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString(0.6 * inch, y, "Verified Skills")
    y -= 0.25 * inch
    skills = card_view.get("skills", [])
    c.setFont("Helvetica-Bold", 9)
    x = 0.6 * inch
    for skill in skills[:8]:
        tw = c.stringWidth(skill, "Helvetica-Bold", 9) + 18
        if x + tw > w - 0.6 * inch:
            x = 0.6 * inch
            y -= 0.3 * inch
        c.setFillColor(colors.HexColor("#EFF6FF"))
        c.setStrokeColor(colors.HexColor("#93C5FD"))
        c.roundRect(x, y - 0.08 * inch, tw, 0.24 * inch, 5, stroke=1, fill=1)
        c.setFillColor(colors.HexColor("#1D4ED8"))
        c.drawString(x + 9, y, skill)
        x += tw + 8

    y -= 0.45 * inch

    # Verified Work Summaries
    c.setFillColor(colors.HexColor("#0A1628"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString(0.6 * inch, y, "Evidence Summaries & Contributions")
    y -= 0.24 * inch
    c.setFont("Helvetica", 9.2)
    c.setFillColor(colors.HexColor("#334155"))
    for item in (card_view.get("work_summaries") or [])[:5]:
        text = str(item)
        if len(text) > 98:
            text = text[:95] + "..."
        c.drawString(0.7 * inch, y, f"• {text}")
        y -= 0.2 * inch

    y -= 0.22 * inch

    # Sources & Certificates
    c.setFillColor(colors.HexColor("#0A1628"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.6 * inch, y, "Evidence Sources & Certificates")
    y -= 0.22 * inch
    c.setFont("Helvetica", 8.8)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(0.7 * inch, y, f"Sources: {', '.join(card_view.get('sources') or ['RINGS_DEMO_ADAPTER'])}")
    y -= 0.19 * inch
    certs = card_view.get("certificate_refs") or []
    if certs:
        for cert in certs[:3]:
            c.drawString(
                0.7 * inch,
                y,
                f"Cert: {cert.get('issuer', 'Unknown')} — {cert.get('course_title', cert.get('filename', ''))} [{cert.get('issuer_verification_status', 'unverified')}]",
            )
            y -= 0.18 * inch
    else:
        c.drawString(0.7 * inch, y, "Certificates: None attached or hidden by candidate privacy preference.")
        y -= 0.18 * inch

    y -= 0.25 * inch

    # Cryptographic Proof Block
    c.setFillColor(colors.HexColor("#F1F5F9"))
    c.roundRect(0.6 * inch, y - 0.95 * inch, w - 1.2 * inch, 1.05 * inch, 6, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#0A1628"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(0.8 * inch, y - 0.18 * inch, "Cryptographic Integrity Proof")
    c.setFont("Courier", 7.8)
    c.setFillColor(colors.HexColor("#1E293B"))
    c.drawString(0.8 * inch, y - 0.4 * inch, f"SHA-256 : {card_view.get('sha256_hash', '')}")
    c.drawString(0.8 * inch, y - 0.58 * inch, f"Key ID  : {card_view.get('key_id', '')}")
    sig = card_view.get("signature_b64", "")
    c.drawString(0.8 * inch, y - 0.76 * inch, f"Ed25519 : {sig[:64]}...")

    y -= 1.25 * inch

    # What this proves / does not prove
    c.setFillColor(colors.HexColor("#0F766E"))
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(0.6 * inch, y, "WHAT SIGNING PROVES")
    c.setFillColor(colors.HexColor("#B45309"))
    c.drawString(w / 2 + 0.15 * inch, y, "WHAT SIGNING DOES NOT PROVE")
    y -= 0.18 * inch
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#334155"))
    proves = [
        "Record has not been modified after signing.",
        "Signature was produced by CertiProof key ID.",
        "Only candidate-approved fields are disclosed.",
    ]
    not_proves = [
        "Absolute certainty of personal authorship.",
        "Unverified certificates are issuer-confirmed.",
        "Demo/synthetic records represent real work.",
    ]
    for i in range(3):
        c.drawString(0.6 * inch, y, f"✓ {proves[i]}")
        c.drawString(w / 2 + 0.15 * inch, y, f"! {not_proves[i]}")
        y -= 0.16 * inch

    # Footer
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#64748B"))
    c.drawString(0.6 * inch, 0.45 * inch, f"Verify URL: {verify_url}")
    c.drawRightString(w - 0.6 * inch, 0.45 * inch, "INCURSION 2027 • CertiProof AI")

    c.showPage()
    c.save()
    return buf.getvalue()
