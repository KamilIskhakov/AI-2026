"""Graph nodes: Observer, Interviewer, Evaluator, Manager, Candidate. Each calls LLM and returns state update."""

import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.language_models import BaseChatModel

# Seconds to wait on 429 before retry
_RATE_LIMIT_WAIT_SEC = 60


def _format_history(chat_history: list[dict]) -> str:
    """Format chat history for context. Expects items with 'role' and 'content'."""
    if not chat_history:
        return "(no prior messages)"
    lines = []
    for m in chat_history:
        role = m.get("role", "unknown")
        content = (m.get("content") or "").strip()
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines) if lines else "(no prior messages)"


def _invoke_llm(llm: BaseChatModel, system: str, user_content: str) -> str:
    """Call LLM; on 429 wait and retry once. Returns assistant content."""
    messages = [
        SystemMessage(content=system),
        HumanMessage(content=user_content),
    ]
    try:
        response = llm.invoke(messages)
    except Exception as e:
        err_str = str(e).lower()
        if "429" in err_str or "rate" in err_str:
            time.sleep(_RATE_LIMIT_WAIT_SEC)
            response = llm.invoke(messages)
        else:
            raise
    content = getattr(response, "content", None) if response else None
    return (content or "").strip()


def make_observer_node(
    llm: BaseChatModel,
    observer_system_prompt: str,
) -> Any:
    """Return observer node function that reads user_message, chat_history and sets observer_instruction."""

    def observer_node(state: dict) -> dict:
        user_message = state.get("user_message") or ""
        chat_history = state.get("chat_history") or []
        hist = _format_history(chat_history)
        user_content = (
            f"Conversation so far:\n{hist}\n\n"
            f"Candidate just said: {user_message}\n\n"
            "Provide a short instruction for the Interviewer (1-3 sentences): what to ask or say next, and how to redirect if off-topic or hallucination."
        )
        out = _invoke_llm(llm, observer_system_prompt, user_content)
        return {"observer_instruction": out}

    return observer_node


def make_interviewer_node(
    llm: BaseChatModel,
    interviewer_system_prompt: str,
) -> Any:
    """Return interviewer node: reads observer_instruction, user_message, chat_history; sets agent_message."""

    def interviewer_node(state: dict) -> dict:
        user_message = state.get("user_message") or ""
        observer_instruction = state.get("observer_instruction") or ""
        chat_history = state.get("chat_history") or []
        hist = _format_history(chat_history)
        user_content = (
            f"Conversation so far:\n{hist}\n\n"
            f"Candidate just said: {user_message}\n\n"
            f"Observer instruction: {observer_instruction}\n\n"
            "Generate your reply to the candidate (only the message to the candidate, no meta-commentary)."
        )
        out = _invoke_llm(llm, interviewer_system_prompt, user_content)
        return {"agent_message": out}

    return interviewer_node


def make_evaluator_node(
    llm: BaseChatModel,
    evaluator_system_prompt: str,
) -> Any:
    """Return evaluator node: reads dialogue_text; sets evaluator_raw."""

    def evaluator_node(state: dict) -> dict:
        dialogue_text = state.get("dialogue_text") or ""
        user_content = (
            "Full interview dialogue (candidate = user, interviewer = assistant):\n\n"
            f"{dialogue_text}\n\n"
            "Produce the JSON evaluation (technical_review, soft_skills, roadmap) as specified."
        )
        out = _invoke_llm(llm, evaluator_system_prompt, user_content)
        return {"evaluator_raw": out}

    return evaluator_node


def make_manager_node(
    llm: BaseChatModel,
    manager_system_prompt: str,
) -> Any:
    """Return manager node: reads dialogue_text, evaluator_raw; sets manager_raw."""

    def manager_node(state: dict) -> dict:
        dialogue_text = state.get("dialogue_text") or ""
        evaluator_raw = state.get("evaluator_raw") or ""
        user_content = (
            "Full interview dialogue:\n\n"
            f"{dialogue_text}\n\n"
            "Evaluator's analysis:\n\n"
            f"{evaluator_raw}\n\n"
            "Produce the JSON decision (grade, hiring_recommendation, confidence_score) as specified."
        )
        out = _invoke_llm(llm, manager_system_prompt, user_content)
        return {"manager_raw": out}

    return manager_node


def make_candidate_node(
    llm: BaseChatModel,
    candidate_system_prompt: str,
) -> Any:
    """Return candidate node: reads interviewer_message, chat_history, candidate_hint; sets candidate_reply."""

    def candidate_node(state: dict) -> dict:
        interviewer_message = state.get("interviewer_message") or ""
        chat_history = state.get("chat_history") or []
        hint = state.get("candidate_hint")
        hist = _format_history(chat_history)
        user_content = (
            f"Conversation so far:\n{hist}\n\n"
            f"The interviewer just said: {interviewer_message}\n\n"
        )
        if hint:
            user_content += (
                f"The candidate should say something like (or with this intent): {hint}\n\n"
                "Output ONLY the candidate's reply (no quotes, no meta-commentary)."
            )
        else:
            user_content += "Respond as the candidate. Output ONLY the candidate's reply."
        out = _invoke_llm(llm, candidate_system_prompt, user_content)
        return {"candidate_reply": out}

    return candidate_node
