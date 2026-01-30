"""One-turn flow: user_message -> Observer (internal) -> Interviewer -> log. No hardcoded prompts in flow."""

from typing import Any, Callable, Protocol

from interview_coach.models import SessionLog
from interview_coach.session_logger import ISessionLogger, IAgentsThoughtsLogger

# Fallback for internal_thoughts when interviewer output is empty (log-only text)
_DEFAULT_INTERVIEWER_SUMMARY = "Сформировал ответ кандидату по инструкции Observer."


def _normalize_observer_text(raw: str) -> str:
    """Strip duplicate [Observer]: prefix so main log has single prefix."""
    s = (raw or "").strip()
    prefix = "[Observer]:"
    if s.startswith(prefix):
        s = s[len(prefix) :].strip()
    return s


def _format_internal_thoughts(observer_text: str, interviewer_text: str) -> str:
    """Format for main log: [Observer]: ...\\n[Interviewer]: ... (one line per agent)."""
    o = (observer_text or "").strip()
    i = (interviewer_text or "").strip() or _DEFAULT_INTERVIEWER_SUMMARY
    return f"[Observer]: {o}\n[Interviewer]: {i}\n"


class IReplyProvider(Protocol):
    """Abstraction for getting agent reply (Dependency Inversion: orchestration depends on this)."""

    def get_observer_instruction(self, context_message: str, chat_history_for_context: list[dict]) -> str:
        """Return Observer's instruction for Interviewer (internal)."""
        ...

    def get_interviewer_reply(
        self,
        user_message: str,
        observer_instruction: str,
        chat_history_for_context: list[dict],
    ) -> str:
        """Return Interviewer's reply to the candidate."""
        ...

    def get_evaluator_feedback(self, dialogue_text: str) -> str:
        """Return Evaluator's structured analysis (technical, soft, roadmap) as raw text/JSON."""
        ...

    def get_manager_decision(self, dialogue_text: str, evaluator_output: str) -> str:
        """Return Manager's hiring decision (grade, recommendation, confidence) as raw text/JSON."""
        ...

    def get_candidate_reply(
        self,
        interviewer_message: str,
        chat_history_for_context: list[dict],
        hint: str | None = None,
    ) -> str:
        """Return Candidate (соискатель) reply for testing/simulation. hint: what the candidate should say or intent."""
        ...


def run_one_turn(
    turn_id: int,
    user_message: str,
    chat_history: list[dict],
    reply_provider: IReplyProvider,
    logger: ISessionLogger,
    is_termination_phrase: Callable[[str], bool],
    thoughts_logger: IAgentsThoughtsLogger | None = None,
) -> tuple[str, bool]:
    """
    Execute one turn: Observer analyzes -> Interviewer replies -> log.
    Writes main log (internal_thoughts summary) and optional separate agents_thoughts file.
    Returns (agent_message, should_stop).
    """
    observer_raw = reply_provider.get_observer_instruction(user_message, chat_history)
    observer_text = _normalize_observer_text(observer_raw)
    agent_message = reply_provider.get_interviewer_reply(
        user_message, observer_raw, chat_history
    )
    _MAX_INTERVIEWER_THOUGHT_LEN = 400
    interviewer_summary = (agent_message or "").strip()
    if len(interviewer_summary) > _MAX_INTERVIEWER_THOUGHT_LEN:
        interviewer_summary = interviewer_summary[:_MAX_INTERVIEWER_THOUGHT_LEN] + "..."
    interviewer_text = interviewer_summary or _DEFAULT_INTERVIEWER_SUMMARY
    internal_thoughts = _format_internal_thoughts(observer_text, interviewer_text)
    logger.append_turn(
        turn_id=turn_id,
        user_message=user_message,
        agent_message=agent_message,
        internal_thoughts=internal_thoughts,
    )
    if thoughts_logger is not None:
        thoughts_logger.append_turn(
            turn_id, observer_text, interviewer_text, candidate_thought=user_message or None
        )
        thoughts_logger.flush()
    return agent_message, is_termination_phrase(user_message.strip())
