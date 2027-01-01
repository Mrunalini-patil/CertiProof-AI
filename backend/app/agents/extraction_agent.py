from typing import Any, Dict, List


class EvidenceExtractionAgent:
    """AGENT 1: Evidence Extraction Agent.

    Structures incoming work-session records, extracts tasks, activities,
    outcomes, skills, timestamps, and preserves source provenance.
    """

    name = "Agent 1: Evidence Extraction Agent"

    def run(self, raw_session: Dict[str, Any]) -> Dict[str, Any]:
        skills: List[str] = raw_session.get("skills") or []
        outcomes: List[str] = raw_session.get("outcomes") or []
        tasks_completed = int(raw_session.get("tasks_completed") or 0)
        problems_solved = int(raw_session.get("problems_solved") or 0)
        duration = float(raw_session.get("duration_minutes") or 0.0)
        git_commits = int(raw_session.get("git_commits") or 0)
        title = str(raw_session.get("title") or "Untitled Session")
        summary = str(raw_session.get("summary") or "")
        activity_type = str(raw_session.get("activity_type") or "work_session")
        project_name = str(raw_session.get("project_name") or "General Workspace")
        source = str(raw_session.get("source") or "RINGS_DEMO_ADAPTER")
        provenance = str(raw_session.get("source_provenance") or source)

        evidence_strength = "direct_metadata" if (outcomes or git_commits > 0 or problems_solved > 0) else "self_reported_sparse"

        extracted_summary = (
            f"Recorded {activity_type.replace('_', ' ')} in '{project_name}' "
            f"({duration:.0f} min): {tasks_completed} task(s), {problems_solved} problem(s) solved, "
            f"{len(outcomes)} outcome artifact(s)."
        )

        return {
            "agent": self.name,
            "session_id": raw_session.get("session_id"),
            "title": title,
            "project_name": project_name,
            "activity_type": activity_type,
            "skills": sorted({s.strip() for s in skills if str(s).strip()}),
            "tasks_completed": tasks_completed,
            "problems_solved": problems_solved,
            "duration_minutes": duration,
            "outcomes": outcomes,
            "git_commits": git_commits,
            "started_at": raw_session.get("started_at"),
            "ended_at": raw_session.get("ended_at"),
            "source": source,
            "source_provenance": provenance,
            "evidence_type": evidence_strength,
            "structured_summary": extracted_summary,
            "raw_description": summary,
        }


extraction_agent = EvidenceExtractionAgent()
