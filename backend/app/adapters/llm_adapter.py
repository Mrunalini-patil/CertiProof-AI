from typing import Any, Dict
import httpx
from ..config import settings


class LLMAdapter:
    """Modular local LLM adapter (Ollama / LM Studio) with deterministic rule-based fallback."""

    def status(self) -> Dict[str, Any]:
        provider = settings.llm_provider.lower()
        if provider == "ollama":
            try:
                r = httpx.get(f"{settings.ollama_base_url}/api/tags", timeout=1.0)
                if r.status_code == 200:
                    return {
                        "provider": "ollama",
                        "model": settings.ollama_model,
                        "connected": True,
                        "mode": "local_llm",
                    }
            except Exception:
                pass
        elif provider == "lmstudio":
            try:
                r = httpx.get(f"{settings.lmstudio_base_url}/models", timeout=1.0)
                if r.status_code == 200:
                    return {
                        "provider": "lmstudio",
                        "model": "local-default",
                        "connected": True,
                        "mode": "local_llm",
                    }
            except Exception:
                pass
        return {
            "provider": "rule_based_fallback",
            "model": "CertiProof Deterministic Heuristic Engine v1",
            "connected": False,
            "mode": "fallback",
            "note": "No live Ollama/LM Studio server configured; using transparent deterministic AI validation rules.",
        }

    def summarize_evidence(self, title: str, skills: list, outcomes: list, status: str) -> str:
        skills_str = ", ".join(skills) if skills else "general problem solving"
        outcomes_str = "; ".join(outcomes[:3]) if outcomes else "limited recorded outcomes"
        return (
            f"Session '{title}' evaluated under status {status}. "
            f"Signals relate to {skills_str} with recorded outputs: {outcomes_str}."
        )


llm_adapter = LLMAdapter()
