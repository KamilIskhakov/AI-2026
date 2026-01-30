"""Tests for orchestration: one turn with mock reply provider and logger."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from interview_coach.orchestration import run_one_turn
from interview_coach.session_logger import FileSessionLogger


class MockReplyProvider:
    """Mock IReplyProvider for tests."""

    def get_observer_instruction(self, context_message: str, chat_history_for_context: list) -> str:
        return "[Observer]: Ask about Python basics."

    def get_interviewer_reply(
        self,
        user_message: str,
        observer_instruction: str,
        chat_history_for_context: list,
    ) -> str:
        return "What do you know about Python data types?"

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
        return "Стоп интервью."


def test_run_one_turn_appends_log(
    temp_log_path: Path,
) -> None:
    """run_one_turn calls logger.append_turn with correct fields."""
    logger = FileSessionLogger(temp_log_path)
    logger.start_session("TestUser")

    def never_term(_: str) -> bool:
        return False

    agent_message, should_stop = run_one_turn(
        turn_id=1,
        user_message="Hello, I am Alex.",
        chat_history=[],
        reply_provider=MockReplyProvider(),
        logger=logger,
        is_termination_phrase=never_term,
    )

    assert agent_message == "What do you know about Python data types?"
    assert should_stop is False
    log = logger.get_log()
    assert len(log.turns) == 1
    assert log.turns[0].user_message == "Hello, I am Alex."
    assert "[Observer]" in log.turns[0].internal_thoughts


def test_run_one_turn_termination_detected(temp_log_path: Path) -> None:
    """run_one_turn returns should_stop=True when message matches termination phrase."""
    logger = FileSessionLogger(temp_log_path)
    logger.start_session("TestUser")

    def term_check(msg: str) -> bool:
        return "стоп интервью" in msg.lower()

    _, should_stop = run_one_turn(
        turn_id=1,
        user_message="Стоп интервью. Давай фидбэк.",
        chat_history=[],
        reply_provider=MockReplyProvider(),
        logger=logger,
        is_termination_phrase=term_check,
    )
    assert should_stop is True
