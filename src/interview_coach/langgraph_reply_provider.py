"""IReplyProvider implementation using a compiled LangGraph (Observer, Interviewer, Evaluator, Manager, Candidate)."""

import time
import uuid

from interview_coach.orchestration import IReplyProvider


_RATE_LIMIT_WAIT_SEC = 60


def _default_config() -> dict:
    """Config with thread_id required by checkpointer for every invoke."""
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


def _invoke_with_retry(graph: object, state: dict, config: dict | None = None, **kwargs: object) -> dict:
    """Invoke graph; on 429 wait and retry once. Return final state (or state at interrupt)."""
    cfg = config if config is not None else _default_config()
    try:
        result = graph.invoke(state, config=cfg, **kwargs)
    except Exception as e:
        err_str = str(e).lower()
        if "429" in err_str or "rate" in err_str:
            time.sleep(_RATE_LIMIT_WAIT_SEC)
            result = graph.invoke(state, config=cfg, **kwargs)
        else:
            raise
    return result if isinstance(result, dict) else dict(result)


class LangGraphReplyProvider(IReplyProvider):
    """
    Uses a compiled LangGraph to implement IReplyProvider.
    Graph is built once with LLM and InterviewContext; each method invokes with appropriate state.
    """

    def __init__(self, compiled_graph: object) -> None:
        self._graph = compiled_graph

    def get_observer_instruction(self, context_message: str, chat_history_for_context: list[dict]) -> str:
        state: dict = {
            "phase": "turn",
            "skip_observer": False,
            "user_message": context_message,
            "chat_history": chat_history_for_context or [],
        }
        result = _invoke_with_retry(self._graph, state, config=_default_config())
        return (result.get("observer_instruction") or "").strip()

    def get_interviewer_reply(
        self,
        user_message: str,
        observer_instruction: str,
        chat_history_for_context: list[dict],
    ) -> str:
        state: dict = {
            "phase": "turn",
            "skip_observer": True,
            "user_message": user_message,
            "observer_instruction": observer_instruction,
            "chat_history": chat_history_for_context or [],
        }
        result = _invoke_with_retry(self._graph, state, config=_default_config())
        return (result.get("agent_message") or "").strip()

    def get_evaluator_feedback(self, dialogue_text: str) -> str:
        state: dict = {
            "phase": "final",
            "skip_evaluator": False,
            "dialogue_text": dialogue_text,
        }
        result = _invoke_with_retry(self._graph, state, config=_default_config())
        return (result.get("evaluator_raw") or "").strip()

    def get_manager_decision(self, dialogue_text: str, evaluator_output: str) -> str:
        state: dict = {
            "phase": "final",
            "skip_evaluator": True,
            "dialogue_text": dialogue_text,
            "evaluator_raw": evaluator_output,
        }
        result = _invoke_with_retry(self._graph, state, config=_default_config())
        return (result.get("manager_raw") or "").strip()

    def get_candidate_reply(
        self,
        interviewer_message: str,
        chat_history_for_context: list[dict],
        hint: str | None = None,
    ) -> str:
        state: dict = {
            "phase": "candidate",
            "interviewer_message": interviewer_message,
            "chat_history": chat_history_for_context or [],
            "candidate_hint": hint,
        }
        result = _invoke_with_retry(self._graph, state, config=_default_config())
        return (result.get("candidate_reply") or "").strip()
