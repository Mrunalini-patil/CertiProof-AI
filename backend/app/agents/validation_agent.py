from datetime import datetime
from typing import Any, Dict, List


def _parse_dt(val: Any) -> datetime | None:
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    try:
        return datetime.fromisoformat(str(val).replace("Z", "+00:00"))
    except ValueError:
        return None


class EvidenceValidationAgent:
    """AGENT 2: Evidence Validation Agent.

    Checks consistency, timestamps, event sequences, completeness, and
    distinguishes direct supporting evidence from inferred/unsupported claims.
    """

    name = "Agent 2: Evidence Validation Agent"

    def run(self, raw_session: Dict[str, Any], extracted: Dict[str, Any], peer_sessions: List[Dict[str, Any]] | None = None) -> Dict[str, Any]:
        issues: List[str] = []
        checks_passed: List[str] = []
        score = 100.0

        start = _parse_dt(raw_session.get("started_at"))
        end = _parse_dt(raw_session.get("ended_at"))
        duration = float(raw_session.get("duration_minutes") or 0.0)
        tasks = int(raw_session.get("tasks_completed") or 0)
        problems = int(raw_session.get("problems_solved") or 0)
        outcomes = raw_session.get("outcomes") or []
        git_commits = int(raw_session.get("git_commits") or 0)
        idle_ratio = float(raw_session.get("idle_ratio") or 0.0)

        # 1. Timestamp validity & consistency
        if not start or not end:
            issues.append("Missing start or end timestamp (incomplete session record).")
            score -= 22
        elif end <= start:
            issues.append("Contradictory timestamps: ended_at is before or equal to started_at.")
            score -= 40
        else:
            wall_minutes = (end - start).total_seconds() / 60.0
            if duration > 0 and abs(wall_minutes - duration) > max(15.0, wall_minutes * 0.25):
                issues.append(
                    f"Duration mismatch: recorded {duration:.0f}m vs timestamp span {wall_minutes:.0f}m."
                )
                score -= 25
            else:
                checks_passed.append("Timestamps ordered and consistent with duration.")

        # 2. Check overlaps against peer sessions
        if start and end and peer_sessions:
            for peer in peer_sessions:
                if peer.get("session_id") == raw_session.get("session_id"):
                    continue
                ps = _parse_dt(peer.get("started_at"))
                pe = _parse_dt(peer.get("ended_at"))
                if ps and pe and start < pe and end > ps:
                    overlap_min = (min(end, pe) - max(start, ps)).total_seconds() / 60.0
                    if overlap_min > 20:
                        issues.append(
                            f"Overlaps by {overlap_min:.0f}m with session {peer.get('session_id')}."
                        )
                        score -= 18
                        break

        # 3. Supporting outcomes vs claimed tasks
        meaningful_outcomes = [o for o in outcomes if len(str(o).strip()) >= 10]
        if tasks >= 4 and len(meaningful_outcomes) == 0 and git_commits == 0 and problems == 0:
            issues.append(
                f"Claims {tasks} completed tasks but lacks substantive supporting outcomes or commits."
            )
            score -= 32
        elif tasks > 0 and (len(meaningful_outcomes) > 0 or git_commits > 0 or problems > 0):
            checks_passed.append("Task claims supported by structured outcomes / problem resolutions.")
        elif len(outcomes) == 0:
            issues.append("Incomplete evidence: no outcome artifacts recorded for this session.")
            score -= 20

        # 4. Distinguish direct vs inferred claims
        if len(meaningful_outcomes) > 0 or git_commits > 0:
            evidence_classification = "DIRECT_AND_SUPPORTED"
        elif tasks > 0 and duration < 25 and idle_ratio > 0.35:
            evidence_classification = "UNSUPPORTED_CLAIM"
            issues.append("Short, mostly idle session paired with high task claim — classified as unsupported.")
            score -= 25
        else:
            evidence_classification = "PARTIAL_OR_INFERRED"
            score -= 10

        # 5. Long session check — nuanced (do NOT blindly reject long sessions!)
        if duration > 360:
            if idle_ratio > 0.50 or (problems == 0 and git_commits == 0 and len(meaningful_outcomes) == 0):
                issues.append(
                    f"Extended session ({duration:.0f}m) paired with high idle ratio ({idle_ratio*100:.0f}%) and sparse progress."
                )
                score -= 28
            else:
                checks_passed.append(
                    f"Long session ({duration:.0f}m) has active output; not flagged solely for length."
                )

        # 6. Skill alignment check
        skills = extracted.get("skills") or []
        if not skills:
            issues.append("No skills mapped to session.")
            score -= 10
        else:
            checks_passed.append(f"Mapped skills: {', '.join(skills)}.")

        score = max(0.0, min(96.0, round(score, 1)))
        if score >= 75 and not any("Contradictory" in i or "unsupported" in i.lower() for i in issues):
            status = "PASS"
        elif score >= 35 and not any("Contradictory" in i for i in issues):
            status = "NEEDS_REVIEW"
        else:
            status = "FAIL"

        return {
            "agent": self.name,
            "status": status,
            "validation_score": score,
            "evidence_classification": evidence_classification,
            "checks_passed": checks_passed,
            "issues": issues,
            "direct_vs_inferred_note": (
                "Direct signals include timestamps, git commit counts, and quiz/outcome records. "
                "Skill proficiency remains an inference bounded by observed evidence."
            ),
        }


validation_agent = EvidenceValidationAgent()
