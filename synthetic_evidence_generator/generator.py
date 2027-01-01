"""Standalone Synthetic Evidence Generator for CertiProof AI.

Generates controlled, labelled test logs for three personas WITHOUT hardcoding
verification outcomes. Both synthetic logs and Rings demo records pass through
the exact same extraction, validation, fraud detection, and decision pipeline.
"""

import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List


SCENARIOS: Dict[str, Dict[str, str]] = {
    "genuine_worker": {
        "key": "genuine_worker",
        "title": "Persona A — Genuine Worker",
        "description": "Natural work-session durations, varied human interaction cadence, progressive project commits, learning activity, and consistent timestamps.",
        "ground_truth": "GENUINE",
        "expected_decision": "VERIFIED",
    },
    "padded_profile": {
        "key": "padded_profile",
        "title": "Persona B — Padded Profile",
        "description": "Excessively long sessions with high idle ratios, inflated task counts, and sparse verifiable outcomes or commits.",
        "ground_truth": "PADDED",
        "expected_decision": "FLAGGED",
    },
    "scripted_fake": {
        "key": "scripted_fake",
        "title": "Persona C — Scripted Fake",
        "description": "Highly repetitive event sequences, artificially constant intervals, duplicate sessions, copy-paste bursts, and contradictory timestamps.",
        "ground_truth": "SCRIPTED_FAKE",
        "expected_decision": "FLAGGED",
    },
}


def generate_scenario(scenario: str, seed: int | None = None) -> Dict[str, Any]:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario '{scenario}'. Expected one of: {list(SCENARIOS.keys())}")

    rng = random.Random(seed)
    run_tag = uuid.uuid4().hex[:6].upper()
    base = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    meta = SCENARIOS[scenario]
    logs: List[Dict[str, Any]] = []

    if scenario == "genuine_worker":
        topics = [
            ("REST API Schema & Auth Refactor", "AgriPulse Backend", ["Python", "FastAPI", "SQL"], "workflow_built",
             "Implemented Pydantic validation models and parameterized SQLite queries with rollback tests.",
             ["auth_guard.py created", "14 pytest assertions passing", "API latency checked"]),
            ("Database Indexing & Migration Check", "AgriPulse Backend", ["SQL", "PostgreSQL"], "problem_solved",
             "Profiled slow aggregation query and added composite index on (region, recorded_at).",
             ["EXPLAIN plan verified", "Query time reduced 38%", "Migration script reviewed"]),
            ("Async CSV Pipeline Learning Lab", "Data Engineering Track", ["Python", "ETL"], "learning_session",
             "Practiced chunked parsing, error quarantine queues, and idempotent upserts with quiz.",
             ["Quiz score 9/10", "Pipeline benchmark documented"]),
            ("Unit Test Coverage & Edge Cases", "AgriPulse Backend", ["Python", "Testing"], "task_completed",
             "Wrote boundary tests for timezone offsets, duplicate event IDs, and malformed payloads.",
             ["Coverage rose 64% to 89%", "PR #22 merged cleanly"]),
        ]
        for idx, (title, proj, skills, act_type, summary, outcomes) in enumerate(topics):
            duration = rng.randint(68, 128)
            start = base + timedelta(days=idx * 2, hours=rng.randint(0, 3))
            end = start + timedelta(minutes=duration)
            intervals = [rng.randint(36, 148) for _ in range(9)]
            logs.append({
                "session_id": f"SYN-GEN-{run_tag}-{idx+1:02d}",
                "title": title,
                "summary": summary,
                "activity_type": act_type,
                "project_name": proj,
                "skills": skills,
                "duration_minutes": duration,
                "started_at": start.isoformat(),
                "ended_at": end.isoformat(),
                "tasks_completed": rng.randint(2, 4),
                "problems_solved": rng.randint(1, 2),
                "outcomes": outcomes,
                "interaction_intervals_sec": intervals,
                "idle_ratio": round(rng.uniform(0.08, 0.19), 2),
                "paste_ratio": round(rng.uniform(0.03, 0.14), 2),
                "git_commits": rng.randint(2, 5),
                "event_sequence": ["open", "edit", "test", "debug", "edit", "commit", "review", "save"],
                "source": "SYNTHETIC_TEST_DATA",
                "source_provenance": f"Synthetic Evidence Generator • scenario={scenario}",
                "is_synthetic": True,
                "ground_truth_label": meta["ground_truth"],
            })

    elif scenario == "padded_profile":
        for idx in range(3):
            duration = rng.randint(430, 580)
            start = base + timedelta(days=idx * 2, hours=0)
            end = start + timedelta(minutes=duration)
            # Slightly varied intervals (not a bot!) but heavily idle & low output
            intervals = [rng.randint(120, 420) for _ in range(7)]
            logs.append({
                "session_id": f"SYN-PAD-{run_tag}-{idx+1:02d}",
                "title": f"Extended Full-Stack Workspace Marathon #{idx+1}",
                "summary": f"Worked continuously on platform tasks and reviewed docs for {duration} minutes.",
                "activity_type": "work_session",
                "project_name": "Inflated Capstone Dashboard",
                "skills": ["Python", "React", "AWS", "System Design"],
                "duration_minutes": duration,
                "started_at": start.isoformat(),
                "ended_at": end.isoformat(),
                "tasks_completed": rng.randint(9, 14),
                "problems_solved": 0,
                "outcomes": ["checked"],  # sparse non-substantive outcome
                "interaction_intervals_sec": intervals,
                "idle_ratio": round(rng.uniform(0.64, 0.84), 2),
                "paste_ratio": round(rng.uniform(0.18, 0.34), 2),
                "git_commits": 0,
                "event_sequence": ["open", "idle", "scroll", "idle", "click", "idle", "save"],
                "source": "SYNTHETIC_TEST_DATA",
                "source_provenance": f"Synthetic Evidence Generator • scenario={scenario}",
                "is_synthetic": True,
                "ground_truth_label": meta["ground_truth"],
            })

    elif scenario == "scripted_fake":
        const_iv = rng.choice([25, 30, 35])
        dup_id = f"SYN-SCR-{run_tag}-01"
        logs.append({
            "session_id": dup_id,
            "title": "Automated Workflow Loop Execution #1",
            "summary": "Completed task. Completed task. Completed task. Completed task. Saved file.",
            "activity_type": "work_session",
            "project_name": "Bot-Driven Demo Repo",
            "skills": ["Python", "Deep Learning", "DevOps"],
            "duration_minutes": 480,
            "started_at": base.isoformat(),
            "ended_at": (base + timedelta(hours=8)).isoformat(),
            "tasks_completed": 22,
            "problems_solved": 0,
            "outcomes": ["done"],
            "interaction_intervals_sec": [const_iv] * 10,
            "idle_ratio": 0.72,
            "paste_ratio": 0.89,
            "git_commits": 0,
            "event_sequence": ["open", "copy", "paste", "save"] * 3,
            "source": "SYNTHETIC_TEST_DATA",
            "source_provenance": f"Synthetic Evidence Generator • scenario={scenario}",
            "is_synthetic": True,
            "ground_truth_label": meta["ground_truth"],
        })
        # Second log: duplicate + overlapping timestamps
        logs.append({
            "session_id": f"SYN-SCR-{run_tag}-02",
            "title": "Automated Workflow Loop Execution #2",
            "summary": "Completed task. Completed task. Completed task. Completed task. Saved file.",
            "activity_type": "work_session",
            "project_name": "Bot-Driven Demo Repo",
            "skills": ["Python", "Deep Learning", "DevOps"],
            "duration_minutes": 1100,  # impossible uninterrupted duration
            "started_at": (base + timedelta(hours=6)).isoformat(),
            "ended_at": (base + timedelta(hours=4)).isoformat(),  # contradictory end < start!
            "tasks_completed": 25,
            "problems_solved": 0,
            "outcomes": ["done"],
            "interaction_intervals_sec": [const_iv] * 9,
            "idle_ratio": 0.81,
            "paste_ratio": 0.93,
            "git_commits": 0,
            "duplicate_of": dup_id,
            "event_sequence": ["open", "copy", "paste", "save"] * 3,
            "source": "SYNTHETIC_TEST_DATA",
            "source_provenance": f"Synthetic Evidence Generator • scenario={scenario}",
            "is_synthetic": True,
            "ground_truth_label": meta["ground_truth"],
        })
        # Third log: rapid quiz retry burst
        logs.append({
            "session_id": f"SYN-SCR-{run_tag}-03",
            "title": "Rapid Quiz Retry Burst",
            "summary": "Quiz submitted. Quiz submitted. Quiz submitted. Quiz submitted. Quiz submitted.",
            "activity_type": "quiz_attempt",
            "project_name": "Certification Sprint",
            "skills": ["Deep Learning"],
            "duration_minutes": 8,
            "started_at": (base + timedelta(days=1, hours=2)).isoformat(),
            "ended_at": (base + timedelta(days=1, hours=2, minutes=8)).isoformat(),
            "tasks_completed": 15,
            "problems_solved": 0,
            "outcomes": ["quiz_submitted"],
            "interaction_intervals_sec": [20] * 8,
            "idle_ratio": 0.04,
            "paste_ratio": 0.78,
            "quiz_attempts": 15,
            "event_sequence": ["open", "paste", "submit", "open", "paste", "submit", "open", "paste", "submit"],
            "source": "SYNTHETIC_TEST_DATA",
            "source_provenance": f"Synthetic Evidence Generator • scenario={scenario}",
            "is_synthetic": True,
            "ground_truth_label": meta["ground_truth"],
        })

    return {
        "scenario": scenario,
        "meta": meta,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "records": logs,
        "note": "No verification outcomes are hardcoded in this generator. Logs are evaluated independently by the shared CertiProof AI pipeline.",
    }


def generate_all_scenarios(seed: int | None = None) -> List[Dict[str, Any]]:
    return [generate_scenario(k, seed=seed) for k in SCENARIOS]
