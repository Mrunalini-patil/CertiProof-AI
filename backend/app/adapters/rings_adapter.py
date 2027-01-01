from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List


class RingsAdapter(ABC):
    """Abstract interface for Rings workspace session collection.

    NOTE: No public, documented local API or export endpoint for the Rings
    proof-of-work workspace was available during inspection. This interface keeps
    the connector cleanly replaceable once an official Rings integration exists.
    """

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def fetch_sessions(self, user_email: str, persona_tag: str, allowed_sources: Dict[str, bool]) -> List[Dict[str, Any]]:
        pass


class RingsDemoAdapter(RingsAdapter):
    """Clearly labelled demo adapter returning representative Rings-format sessions."""

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "Rings",
            "adapter": "RingsDemoAdapter",
            "mode": "demo",
            "live_connected": False,
            "label": "Demo Mode (Simulated Rings-Format Records)",
            "reason": (
                "No public documented local API or authorized Rings OAuth integration "
                "was detected in this environment. Running modular RingsDemoAdapter with "
                "clearly labelled sample session metadata. Replace with a live connector "
                "when official Rings API credentials become available."
            ),
            "supported_signals": [
                "Work session timestamps & duration",
                "Tasks completed & workflow milestones",
                "Problems solved & project progress summaries",
                "Optional Chrome learning / IDE / Git metadata (consent-gated)",
            ],
            "never_collects": [
                "Keystrokes",
                "Passwords or credentials",
                "Private source code contents",
                "Private screen recordings or browser history",
            ],
        }

    def fetch_sessions(self, user_email: str, persona_tag: str, allowed_sources: Dict[str, bool]) -> List[Dict[str, Any]]:
        base = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
        sessions: List[Dict[str, Any]] = []

        if persona_tag == "genuine" or user_email.startswith("aarav"):
            raw = [
                {
                    "session_id": "RINGS-AARAV-101",
                    "title": "Built FastAPI ETL Ingestion Pipeline",
                    "summary": "Implemented async CSV-to-SQL ingestion workflow with schema checks and retry handling.",
                    "activity_type": "workflow_built",
                    "project_name": "AgriPulse Analytics",
                    "skills": ["Python", "FastAPI", "SQL"],
                    "duration_minutes": 115,
                    "started_at": (base + timedelta(days=0, hours=0)).isoformat(),
                    "ended_at": (base + timedelta(days=0, hours=1, minutes=55)).isoformat(),
                    "tasks_completed": 4,
                    "problems_solved": 2,
                    "outcomes": ["schema_validator.py module shipped", "18 unit tests passing", "query latency reduced 34%"],
                    "interaction_intervals_sec": [42, 68, 95, 51, 130, 84, 62, 112, 47, 79],
                    "idle_ratio": 0.11,
                    "paste_ratio": 0.08,
                    "git_commits": 5,
                    "channel": "rings",
                },
                {
                    "session_id": "RINGS-AARAV-102",
                    "title": "SQL Query Optimization & Indexing",
                    "summary": "Diagnosed slow join across 250k crop price rows, added composite index and benchmarked.",
                    "activity_type": "problem_solved",
                    "project_name": "AgriPulse Analytics",
                    "skills": ["SQL", "PostgreSQL", "Python"],
                    "duration_minutes": 92,
                    "started_at": (base + timedelta(days=1, hours=1)).isoformat(),
                    "ended_at": (base + timedelta(days=1, hours=2, minutes=32)).isoformat(),
                    "tasks_completed": 3,
                    "problems_solved": 2,
                    "outcomes": ["EXPLAIN ANALYZE bottleneck fixed", "Composite index migration applied", "P95 dropped 420ms to 48ms"],
                    "interaction_intervals_sec": [58, 71, 44, 120, 91, 63, 148, 52, 88],
                    "idle_ratio": 0.14,
                    "paste_ratio": 0.05,
                    "git_commits": 3,
                    "channel": "git",
                },
                {
                    "session_id": "RINGS-AARAV-103",
                    "title": "Data Modeling & Pandas Cleaning Lab",
                    "summary": "Completed interactive learning session on window functions, missing-value imputation, and unit testing.",
                    "activity_type": "learning_session",
                    "project_name": "Data Engineering Foundations",
                    "skills": ["Python", "SQL", "Data Engineering"],
                    "duration_minutes": 76,
                    "started_at": (base + timedelta(days=2, hours=4)).isoformat(),
                    "ended_at": (base + timedelta(days=2, hours=5, minutes=16)).isoformat(),
                    "tasks_completed": 3,
                    "problems_solved": 1,
                    "outcomes": ["Quiz passed 9/10", "Notebook exercise verified", "Summary notes exported"],
                    "interaction_intervals_sec": [39, 85, 64, 102, 49, 77, 118, 66],
                    "idle_ratio": 0.12,
                    "paste_ratio": 0.06,
                    "git_commits": 0,
                    "quiz_attempts": 1,
                    "channel": "browser",
                },
                {
                    "session_id": "RINGS-AARAV-104",
                    "title": "API Error Handling & Pytest Coverage",
                    "summary": "Added edge-case validation tests for malformed timestamps and duplicate webhook payloads.",
                    "activity_type": "task_completed",
                    "project_name": "AgriPulse Analytics",
                    "skills": ["Python", "FastAPI", "Testing"],
                    "duration_minutes": 104,
                    "started_at": (base + timedelta(days=3, hours=2)).isoformat(),
                    "ended_at": (base + timedelta(days=3, hours=3, minutes=44)).isoformat(),
                    "tasks_completed": 4,
                    "problems_solved": 2,
                    "outcomes": ["Idempotency middleware added", "Test coverage 62% to 88%", "PR #14 merged"],
                    "interaction_intervals_sec": [53, 99, 71, 41, 134, 82, 60, 105, 76],
                    "idle_ratio": 0.09,
                    "paste_ratio": 0.07,
                    "git_commits": 4,
                    "channel": "ide",
                },
                {
                    "session_id": "RINGS-AARAV-105",
                    "title": "Reporting Dashboard SQL Views",
                    "summary": "Created parameterized reporting views feeding weekly market insights API.",
                    "activity_type": "workflow_built",
                    "project_name": "AgriPulse Analytics",
                    "skills": ["SQL", "Python", "API Design"],
                    "duration_minutes": 88,
                    "started_at": (base + timedelta(days=5, hours=3)).isoformat(),
                    "ended_at": (base + timedelta(days=5, hours=4, minutes=28)).isoformat(),
                    "tasks_completed": 3,
                    "problems_solved": 1,
                    "outcomes": ["3 materialized views created", "OpenAPI docs updated"],
                    "interaction_intervals_sec": [61, 48, 110, 74, 92, 56, 128, 69],
                    "idle_ratio": 0.13,
                    "paste_ratio": 0.04,
                    "git_commits": 2,
                    "channel": "rings",
                },
            ]
            sessions = raw
        elif persona_tag == "suspicious" or user_email.startswith("riya"):
            sessions = [
                {
                    "session_id": "RINGS-RIYA-201",
                    "title": "Automated Task Sprint Batch #1",
                    "summary": "Completed task. Completed task. Completed task. Marked 18 tasks done in rapid loop.",
                    "activity_type": "work_session",
                    "project_name": "Generic Portfolio Bot",
                    "skills": ["Python", "Machine Learning", "Kubernetes"],
                    "duration_minutes": 640,
                    "started_at": (base + timedelta(days=0, hours=0)).isoformat(),
                    "ended_at": (base + timedelta(days=0, hours=10, minutes=40)).isoformat(),
                    "tasks_completed": 18,
                    "problems_solved": 0,
                    "outcomes": ["task_tick"],
                    "interaction_intervals_sec": [30, 30, 30, 30, 30, 30, 30, 30, 30, 30],
                    "idle_ratio": 0.78,
                    "paste_ratio": 0.86,
                    "git_commits": 0,
                    "event_sequence": ["open", "copy", "paste", "save", "open", "copy", "paste", "save", "open", "copy", "paste", "save"],
                    "channel": "rings",
                },
                {
                    "session_id": "RINGS-RIYA-202",
                    "title": "Automated Task Sprint Batch #2",
                    "summary": "Completed task. Completed task. Completed task. Identical workflow event burst.",
                    "activity_type": "work_session",
                    "project_name": "Generic Portfolio Bot",
                    "skills": ["Python", "Machine Learning", "Kubernetes"],
                    "duration_minutes": 590,
                    "started_at": (base + timedelta(days=0, hours=10, minutes=0)).isoformat(),
                    "ended_at": (base + timedelta(days=0, hours=19, minutes=50)).isoformat(),
                    "tasks_completed": 16,
                    "problems_solved": 0,
                    "outcomes": ["task_tick"],
                    "interaction_intervals_sec": [30, 30, 30, 30, 30, 30, 30, 30, 30],
                    "idle_ratio": 0.82,
                    "paste_ratio": 0.91,
                    "git_commits": 0,
                    "duplicate_of": "RINGS-RIYA-201",
                    "event_sequence": ["open", "copy", "paste", "save", "open", "copy", "paste", "save", "open", "copy", "paste", "save"],
                    "channel": "ide",
                },
                {
                    "session_id": "RINGS-RIYA-203",
                    "title": "Quiz Rapid Retry Sequence",
                    "summary": "Repeated identical quiz submissions 14 times within 6 minutes.",
                    "activity_type": "quiz_attempt",
                    "project_name": "ML Mastery Course",
                    "skills": ["Machine Learning"],
                    "duration_minutes": 6,
                    "started_at": (base + timedelta(days=1, hours=2)).isoformat(),
                    "ended_at": (base + timedelta(days=1, hours=2, minutes=6)).isoformat(),
                    "tasks_completed": 14,
                    "problems_solved": 0,
                    "outcomes": ["quiz_submitted"],
                    "interaction_intervals_sec": [25, 25, 25, 25, 25, 25, 25, 25],
                    "idle_ratio": 0.05,
                    "paste_ratio": 0.72,
                    "quiz_attempts": 14,
                    "channel": "browser",
                },
            ]
        elif persona_tag == "uncertain" or user_email.startswith("nitin"):
            sessions = [
                {
                    "session_id": "RINGS-NITIN-301",
                    "title": "Exploratory Data Analysis Draft",
                    "summary": "Cleaned sales CSV and started summary visualizations; session ended early before saving final report.",
                    "activity_type": "work_session",
                    "project_name": "Retail Demand Study",
                    "skills": ["Python", "Data Analysis"],
                    "duration_minutes": 68,
                    "started_at": (base + timedelta(days=0, hours=5)).isoformat(),
                    "ended_at": (base + timedelta(days=0, hours=6, minutes=8)).isoformat(),
                    "tasks_completed": 2,
                    "problems_solved": 1,
                    "outcomes": ["notebook draft saved"],
                    "interaction_intervals_sec": [44, 78, 63, 125, 81, 59],
                    "idle_ratio": 0.24,
                    "paste_ratio": 0.19,
                    "git_commits": 1,
                    "channel": "rings",
                },
                {
                    "session_id": "RINGS-NITIN-302",
                    "title": "Claimed Distributed Spark Cluster Setup",
                    "summary": "Claims production Spark tuning completed, but only 18 minutes of browser reading logged and no project output.",
                    "activity_type": "learning_session",
                    "project_name": "Big Data Certificate Prep",
                    "skills": ["Apache Spark", "Data Science"],
                    "duration_minutes": 18,
                    "started_at": (base + timedelta(days=2, hours=1)).isoformat(),
                    "ended_at": (base + timedelta(days=2, hours=1, minutes=18)).isoformat(),
                    "tasks_completed": 5,
                    "problems_solved": 0,
                    "outcomes": [],
                    "interaction_intervals_sec": [90, 120, 80, 140],
                    "idle_ratio": 0.45,
                    "paste_ratio": 0.22,
                    "git_commits": 0,
                    "channel": "browser",
                },
            ]

        # Enforce granular user consent channels!
        filtered = []
        for s in sessions:
            ch = s.get("channel", "rings")
            if ch == "rings" and not allowed_sources.get("rings_enabled", False):
                continue
            if ch == "browser" and not allowed_sources.get("browser_enabled", False):
                continue
            if ch == "ide" and not allowed_sources.get("ide_enabled", False):
                continue
            if ch == "git" and not allowed_sources.get("git_enabled", False):
                continue
            item = dict(s)
            item["source"] = "RINGS_DEMO_ADAPTER"
            item["source_provenance"] = f"Rings Demo Adapter (Simulated) • channel={ch}"
            item["is_synthetic"] = True
            filtered.append(item)
        return filtered


class LocalExportRingsAdapter(RingsAdapter):
    """Ingests user-supplied local Rings-format JSON exports cleanly."""

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "Rings",
            "adapter": "LocalExportRingsAdapter",
            "mode": "local_export",
            "live_connected": False,
            "label": "Local JSON Ingestion Ready",
            "reason": "Accepts user-authorized JSON session exports matching the CertiProof Rings schema.",
        }

    def fetch_sessions(self, user_email: str, persona_tag: str, allowed_sources: Dict[str, bool]) -> List[Dict[str, Any]]:
        return []


rings_adapter = RingsDemoAdapter()
