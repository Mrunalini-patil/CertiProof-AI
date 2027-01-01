import time
from datetime import datetime, timezone
from typing import Any, Dict, List

from .extraction_agent import extraction_agent
from .validation_agent import validation_agent
from .fraud_agent import fraud_agent


class DecisionEngine:
    """Central Decision Engine combining all independent evidence agents."""

    DEFAULT_POLICY = {
        "auto_verify_min_confidence": 74.0,
        "flag_min_risk": 55.0,
        "review_min_risk": 25.0,
    }

    def evaluate_session(
        self,
        raw_session: Dict[str, Any],
        peer_sessions: List[Dict[str, Any]] | None = None,
        policy: Dict[str, float] | None = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        pol = {**self.DEFAULT_POLICY, **(policy or {})}

        extracted = extraction_agent.run(raw_session)
        validated = validation_agent.run(raw_session, extracted, peer_sessions=peer_sessions)
        fraud = fraud_agent.run(raw_session, peer_sessions=peer_sessions)

        val_score = float(validated["validation_score"])
        risk_score = float(fraud["risk_score"])

        # Weighted confidence: rewards validation quality and penalizes fraud risk
        confidence = max(0.0, min(96.0, round(val_score * 0.65 + (100.0 - risk_score) * 0.35, 1)))

        if risk_score >= pol["flag_min_risk"] or validated["status"] == "FAIL":
            status = "FLAGGED"
            explanation = (
                f"Flagged due to elevated risk score ({risk_score:.1f}/100) and/or validation failure "
                f"({validated['validation_score']:.1f}/100). Primary finding: {fraud['primary_reason']}"
            )
        elif (
            risk_score >= pol["review_min_risk"]
            or validated["status"] == "NEEDS_REVIEW"
            or confidence < pol["auto_verify_min_confidence"]
        ):
            status = "NEEDS_HUMAN_REVIEW"
            reason = validated["issues"][0] if validated["issues"] else fraud["primary_reason"]
            explanation = (
                f"Routed to human review (confidence {confidence:.1f}%, risk {risk_score:.1f}/100). "
                f"Reason: {reason}"
            )
        else:
            status = "VERIFIED"
            explanation = (
                f"Passed automated extraction, consistency validation ({val_score:.1f}/100), "
                f"and anomaly screening (risk {risk_score:.1f}/100). Eligible for proof card inclusion."
            )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return {
            "status": status,
            "confidence_score": confidence,
            "risk_score": risk_score,
            "explanation": explanation,
            "processing_ms": elapsed_ms,
            "decided_at": datetime.now(timezone.utc).isoformat(),
            "evidence_refs": [extracted.get("session_id")],
            "agent_results": {
                "extraction": extracted,
                "validation": validated,
                "fraud": fraud,
            },
        }


decision_engine = DecisionEngine()
