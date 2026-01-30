"""State schema for the interview LangGraph. All fields optional for partial updates."""

from typing import Any, Literal, TypedDict


class InterviewGraphState(TypedDict, total=False):
    """State shared across graph nodes. Keys used per phase."""

    phase: Literal["turn", "final", "candidate"]
    chat_history: list[dict[str, Any]]
    turn_id: int

    # Turn phase
    user_message: str
    skip_observer: bool
    observer_instruction: str
    agent_message: str

    # Final phase
    dialogue_text: str
    skip_evaluator: bool  # when True, route from START to manager (for get_manager_decision)
    evaluator_raw: str
    manager_raw: str

    # Candidate phase
    interviewer_message: str
    candidate_hint: str | None
    candidate_reply: str
