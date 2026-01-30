"""Tests for run_session_sync with mock reply provider (no API call)."""

from pathlib import Path

import pytest

from interview_coach.run_session import run_session_sync, run_session_sync_with_candidate_agent
from interview_coach.orchestration import IReplyProvider


class MockReplyProviderSync(IReplyProvider):
    """Mock provider for sync session test."""

    def get_observer_instruction(self, context_message: str, chat_history_for_context: list) -> str:
        return "Ask about Python."

    def get_interviewer_reply(
        self,
        user_message: str,
        observer_instruction: str,
        chat_history_for_context: list,
    ) -> str:
        return "What do you know about Python?"

    def get_evaluator_feedback(self, dialogue_text: str) -> str:
        return "{}"

    def get_manager_decision(self, dialogue_text: str, evaluator_output: str) -> str:
        return "{}"

    def get_candidate_reply(
        self,
        interviewer_message: str,
        chat_history_for_context: list,
        hint: str | None = None,
    ) -> str:
        if hint is not None:
            return hint
        return "Стоп интервью. Давай фидбэк."


def test_run_session_sync_empty_messages(temp_log_path: Path, temp_thoughts_path: Path) -> None:
    """run_session_sync with empty messages returns log with 0 turns."""
    result = run_session_sync(
        "Alex",
        "Backend Developer",
        "Junior",
        "Django, SQL",
        [],
        log_path=temp_log_path,
        agents_thoughts_path=temp_thoughts_path,
        reply_provider=MockReplyProviderSync(),
    )
    assert result is not None
    assert result.participant_name == "Alex"
    assert len(result.turns) == 0
    assert result.final_feedback is not None


def test_run_session_sync_one_turn(temp_log_path: Path, temp_thoughts_path: Path) -> None:
    """run_session_sync with one message produces one turn in log."""
    result = run_session_sync(
        "Bob",
        "Backend",
        "Middle",
        "Python",
        ["Hello, I am Bob."],
        log_path=temp_log_path,
        agents_thoughts_path=temp_thoughts_path,
        reply_provider=MockReplyProviderSync(),
    )
    assert result is not None
    assert len(result.turns) == 1
    assert result.turns[0].user_message == "Hello, I am Bob."
    assert "Python" in result.turns[0].agent_message


def test_run_session_sync_with_candidate_agent_literal(
    temp_log_path: Path, temp_thoughts_path: Path
) -> None:
    """run_session_sync_with_candidate_agent: initial hint only, then free turn ends with termination phrase."""
    result = run_session_sync_with_candidate_agent(
        "Alex",
        "Backend",
        "Junior",
        "Django",
        candidate_hints=["Hello, I am Alex."],
        use_literal_hints=True,
        log_path=temp_log_path,
        agents_thoughts_path=temp_thoughts_path,
        reply_provider=MockReplyProviderSync(),
    )
    assert result is not None
    assert result.participant_name == "Alex"
    assert len(result.turns) >= 2
    assert result.turns[0].user_message == "Hello, I am Alex."
    assert "стоп" in result.turns[-1].user_message.lower()
    assert result.final_feedback is not None
