from typing import Any, Dict, List


class CertificateVerificationAgent:
    """AGENT 4: Certificate and Document Verification Agent.

    Validates extracted OCR fields, detects missing metadata, duplicate IDs,
    suspicious PDF editor clues, and checks whether an authorized issuer
    verification mechanism is available. NEVER treats appearance alone as proof.
    """

    name = "Agent 4: Certificate Verification Agent"

    KNOWN_ISSUER_URLS = {
        "ibm": "https://www.credly.com/ (requires authorized verification check)",
        "coursera": "https://www.coursera.org/verify/ (manual/API check required)",
        "google": "https://www.credly.com/ (requires authorized verification check)",
        "nptel": "https://nptel.ac.in/noc/E_Certificate/ (manual lookup required)",
        "aws": "https://cp.certmetrics.com/ (requires candidate-shared code)",
    }

    def run(
        self,
        issuer: str,
        candidate_name: str,
        certificate_id_code: str,
        issue_date: str,
        course_title: str,
        extracted_text: str,
        metadata: Dict[str, Any],
        is_duplicate: bool,
        expected_candidate_name: str = "",
    ) -> Dict[str, Any]:
        missing_fields: List[str] = []
        flags: List[str] = []
        score = 85.0  # Starts capped below 100 because appearance != issuer proof!

        if not issuer.strip():
            missing_fields.append("issuer")
            score -= 18
        if not candidate_name.strip():
            missing_fields.append("candidate_name")
            score -= 18
        if not certificate_id_code.strip():
            missing_fields.append("certificate_id_code")
            score -= 22
        if not issue_date.strip():
            missing_fields.append("issue_date")
            score -= 14
        if not course_title.strip():
            missing_fields.append("course_title")
            score -= 10

        if is_duplicate:
            flags.append("DUPLICATE_CERTIFICATE_ID: Same certificate ID or file hash already exists in database.")
            score -= 38

        if expected_candidate_name and candidate_name.strip():
            if expected_candidate_name.lower().split()[0] not in candidate_name.lower():
                flags.append(
                    f"NAME_MISMATCH: Document lists '{candidate_name}' while account belongs to '{expected_candidate_name}'."
                )
                score -= 28

        # Check PDF editor alteration clues (soft indicator only)
        producer = f"{metadata.get('producer', '')} {metadata.get('creator', '')}".lower()
        for editor in ("photoshop", "canva", "gimp", "illustrator", "ilovepdf", "sejda"):
            if editor in producer:
                flags.append(f"EDITING_SOFTWARE_METADATA: File metadata references '{editor}' (requires manual check).")
                score -= 18
                break

        if not extracted_text or len(extracted_text.strip()) < 20:
            flags.append("LOW_OCR_TEXT: Minimal selectable text extracted; manual visual/issuer review required.")
            score -= 12

        issuer_key = next((k for k in self.KNOWN_ISSUER_URLS if k in issuer.lower()), None)
        verification_url = self.KNOWN_ISSUER_URLS[issuer_key] if issuer_key else ""

        score = max(0.0, min(78.0, round(score, 1)))  # Hard cap until issuer confirms!

        if is_duplicate:
            status = "FLAGGED"
            recommendation = "Flagged due to duplicate certificate ID or file hash. Human review required."
        elif missing_fields or flags:
            status = "NEEDS_HUMAN_REVIEW"
            recommendation = "Incomplete metadata or soft risk indicators detected. Escalate to issuer with candidate consent."
        else:
            status = "NEEDS_HUMAN_REVIEW"
            recommendation = (
                "Fields appear structurally complete, but document appearance alone CANNOT confirm authenticity. "
                "Request candidate consent to escalate to the issuing organization."
            )

        return {
            "agent": self.name,
            "status": status,
            "confidence_score": score,
            "missing_fields": missing_fields,
            "flags": flags,
            "verification_url": verification_url,
            "issuer_verification_status": "unverified",
            "recommendation": recommendation,
            "authenticity_disclaimer": (
                "CertiProof AI never treats OCR/layout checks as proof of certificate authenticity. "
                "Only confirmed issuer verification establishes authenticity."
            ),
        }


certificate_agent = CertificateVerificationAgent()
