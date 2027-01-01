import math
import statistics
from collections import Counter
from typing import Any, Dict, List


class FraudDetectionAgent:
    """AGENT 3: Fraud Detection Agent.

    Detects scripted repetitive activity, padded sessions, artificially regular
    event intervals, duplicates, impossible durations, rapid quiz retries, and
    unusual bulk copy-paste signals. Does NOT claim certainty over authorship.
    """

    name = "Agent 3: Fraud Detection Agent"

    def run(self, raw_session: Dict[str, Any], peer_sessions: List[Dict[str, Any]] | None = None) -> Dict[str, Any]:
        findings: List[Dict[str, Any]] = []
        risk = 0.0

        duration = float(raw_session.get("duration_minutes") or 0.0)
        tasks = int(raw_session.get("tasks_completed") or 0)
        problems = int(raw_session.get("problems_solved") or 0)
        outcomes = raw_session.get("outcomes") or []
        git_commits = int(raw_session.get("git_commits") or 0)
        idle_ratio = float(raw_session.get("idle_ratio") or 0.0)
        paste_ratio = float(raw_session.get("paste_ratio") or 0.0)
        quiz_attempts = int(raw_session.get("quiz_attempts") or 0)
        intervals = raw_session.get("interaction_intervals_sec") or []
        event_seq = raw_session.get("event_sequence") or []
        summary = str(raw_session.get("summary") or "")

        # 1. Artificial interval regularity (bot/script signature)
        if len(intervals) >= 5:
            mean_iv = statistics.mean(intervals)
            stdev_iv = statistics.pstdev(intervals)
            cv = (stdev_iv / mean_iv) if mean_iv > 0 else 0.0
            if cv < 0.06:
                risk += 38.0
                findings.append({
                    "code": "SCRIPTED_REGULAR_INTERVALS",
                    "severity": "high",
                    "reason": f"Interaction intervals are artificially regular (CV={cv:.3f}, values={intervals[:6]}).",
                    "evidence": f"Mean={mean_iv:.1f}s, StdDev={stdev_iv:.2f}s across {len(intervals)} events.",
                })
            elif cv < 0.14:
                risk += 14.0
                findings.append({
                    "code": "LOW_INTERVAL_VARIANCE",
                    "severity": "medium",
                    "reason": f"Interaction cadence shows unusually low natural variance (CV={cv:.3f}).",
                    "evidence": f"Mean={mean_iv:.1f}s across {len(intervals)} events.",
                })

        # 2. Repetitive event sequence pattern
        if len(event_seq) >= 6:
            unique_ratio = len(set(event_seq)) / len(event_seq)
            bigrams = [tuple(event_seq[i:i+2]) for i in range(len(event_seq) - 1)]
            top_bigram_count = Counter(bigrams).most_common(1)[0][1] if bigrams else 0
            if unique_ratio <= 0.40 and top_bigram_count >= 3:
                risk += 28.0
                findings.append({
                    "code": "REPETITIVE_EVENT_SEQUENCE",
                    "severity": "high",
                    "reason": "Automated-looking repetitive event loop detected.",
                    "evidence": f"Unique event ratio={unique_ratio:.2f}, sequence sample={event_seq[:8]}.",
                })

        # 3. Duplicate / copied summary phrasing
        words = [w.lower().strip(".,;:") for w in summary.split() if w.strip()]
        if len(words) >= 6:
            uniq_word_ratio = len(set(words)) / len(words)
            if uniq_word_ratio < 0.48:
                risk += 22.0
                findings.append({
                    "code": "REPETITIVE_SUMMARY_TEXT",
                    "severity": "medium",
                    "reason": "Session summary contains heavily repeated identical phrasing.",
                    "evidence": f"Unique token ratio={uniq_word_ratio:.2f}.",
                })

        # 4. Padded session heuristic (nuanced: combines duration + idle + output)
        substantive_outputs = len([o for o in outcomes if len(str(o).strip()) >= 10]) + problems + git_commits
        if duration >= 360 and idle_ratio >= 0.55 and substantive_outputs <= 1:
            risk += 34.0
            findings.append({
                "code": "PADDED_SESSION",
                "severity": "high",
                "reason": (
                    f"Session lasted {duration:.0f} min with {idle_ratio*100:.0f}% idle time "
                    f"and minimal verifiable progress ({substantive_outputs} substantive outputs)."
                ),
                "evidence": f"Duration={duration:.0f}m, idle={idle_ratio:.2f}, commits={git_commits}, problems={problems}.",
            })
        elif duration >= 240 and idle_ratio >= 0.45 and substantive_outputs == 0:
            risk += 26.0
            findings.append({
                "code": "LOW_PROGRESS_LONG_SESSION",
                "severity": "medium",
                "reason": "Extended duration with elevated idle ratio and zero supporting outcomes.",
                "evidence": f"Duration={duration:.0f}m, idle={idle_ratio:.2f}.",
            })

        # 5. Impossible or implausible duration
        if duration > 960 or duration < 0:
            risk += 40.0
            findings.append({
                "code": "IMPOSSIBLE_DURATION",
                "severity": "high",
                "reason": f"Reported session duration ({duration:.0f} min) is implausible for a single uninterrupted work session.",
                "evidence": f"duration_minutes={duration}.",
            })

        # 6. Unusual bulk copy-paste signal (only when legitimately exposed)
        if paste_ratio >= 0.65:
            risk += 22.0
            findings.append({
                "code": "HIGH_COPY_PASTE_SIGNAL",
                "severity": "high" if paste_ratio >= 0.8 else "medium",
                "reason": f"Elevated bulk paste ratio ({paste_ratio*100:.0f}%) observed in session metadata.",
                "evidence": "Metadata signal only; does not conclusively prove copied code or plagiarism.",
            })

        # 7. Suspicious quiz retry burst
        if quiz_attempts >= 6 and duration <= 20:
            risk += 30.0
            findings.append({
                "code": "QUIZ_RETRY_BURST",
                "severity": "high",
                "reason": f"{quiz_attempts} quiz attempts recorded within {duration:.0f} min (possible brute-force/scripted attempt).",
                "evidence": f"quiz_attempts={quiz_attempts}, duration_minutes={duration}.",
            })

        # 8. Peer duplicate check (identical title/duration/summary/outcomes or explicit duplicate_of)
        if raw_session.get("duplicate_of"):
            risk += 30.0
            findings.append({
                "code": "DUPLICATE_EVENT_PATTERN",
                "severity": "high",
                "reason": f"Record mirrors prior session {raw_session.get('duplicate_of')} with near-identical telemetry.",
                "evidence": f"duplicate_of={raw_session.get('duplicate_of')}.",
            })
        elif peer_sessions:
            cur_sig = (
                str(raw_session.get("summary", "")).strip().lower(),
                tuple(sorted(str(o) for o in outcomes)),
            )
            for peer in peer_sessions:
                if peer.get("session_id") == raw_session.get("session_id"):
                    continue
                peer_sig = (
                    str(peer.get("summary", "")).strip().lower(),
                    tuple(sorted(str(o) for o in (peer.get("outcomes") or []))),
                )
                if cur_sig[0] and cur_sig == peer_sig:
                    risk += 24.0
                    findings.append({
                        "code": "DUPLICATE_PEER_SESSION",
                        "severity": "medium",
                        "reason": f"Summary and outcomes duplicate session {peer.get('session_id')}.",
                        "evidence": f"Matched peer session {peer.get('session_id')}.",
                    })
                    break

        # 9. Claim-to-evidence mismatch (many tasks with zero outcomes)
        if tasks >= 8 and substantive_outputs == 0 and duration > 0:
            rate = tasks / max(duration / 60.0, 0.1)
            risk += 24.0
            findings.append({
                "code": "INFLATED_TASK_CLAIM",
                "severity": "medium",
                "reason": f"High task claim ({tasks} tasks, ~{rate:.1f}/hr) without corresponding commits, solutions, or artifacts.",
                "evidence": f"tasks_completed={tasks}, substantive_outputs={substantive_outputs}.",
            })

        risk = max(0.0, min(100.0, round(risk, 1)))
        # Confidence reflects richness of telemetry signals inspected
        signal_count = sum([
            1 if len(intervals) >= 5 else 0,
            1 if duration > 0 else 0,
            1 if "idle_ratio" in raw_session else 0,
            1 if "paste_ratio" in raw_session else 0,
            1 if outcomes else 0,
        ])
        confidence = round(min(0.95, 0.45 + 0.1 * signal_count), 2)

        if risk >= 55:
            action = "FLAG_FOR_INVESTIGATION"
        elif risk >= 25:
            action = "ROUTE_TO_HUMAN_REVIEW"
        else:
            action = "ALLOW_AUTOMATIC_VERIFICATION"

        return {
            "agent": self.name,
            "risk_score": risk,
            "confidence": confidence,
            "recommended_action": action,
            "findings": findings,
            "primary_reason": findings[0]["reason"] if findings else "No suspicious automation, padding, or duplicate patterns detected.",
            "authorship_disclaimer": (
                "Anomaly detection evaluates metadata signals only. It cannot definitively prove "
                "authorship or plagiarism without independent code/work inspection."
            ),
        }


fraud_agent = FraudDetectionAgent()
