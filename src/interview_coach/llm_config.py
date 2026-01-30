"""Build LangChain ChatOpenAI from application settings. No hardcoded keys or URLs."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from interview_coach.config import Settings


def create_chat_openai_from_settings(settings: "Settings") -> Any:
    """Create LangChain ChatOpenAI (Mistral-compatible) from Settings for LangGraph nodes."""
    from langchain_openai import ChatOpenAI

    cfg = settings.get_primary_llm_config()
    return ChatOpenAI(
        model=cfg.get("model") or settings.mistral_model,
        api_key=cfg.get("api_key") or "",
        base_url=cfg.get("base_url"),
    )
