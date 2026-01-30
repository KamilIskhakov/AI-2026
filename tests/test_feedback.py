"""Tests for feedback: placeholder, serialization, format_dialogue, build_final_feedback_from_agents."""

from unittest.mock import MagicMock

from interview_coach.feedback import (
    build_final_feedback_from_agents,
    build_placeholder_feedback,
    final_feedback_to_log_value,
    format_dialogue_from_log,
)
from interview_coach.models import SessionLog, TurnRecord


def test_placeholder_feedback_has_decision() -> None:
    """Placeholder contains decision with required fields."""
    fb = build_placeholder_feedback("Alex")
    assert fb.decision.grade in ("Junior", "Middle", "Senior")
    assert fb.decision.hiring_recommendation
    assert 0 <= fb.decision.confidence_score <= 100


def test_final_feedback_to_log_value_serializable() -> None:
    """final_feedback_to_log_value returns dict suitable for JSON."""
    fb = build_placeholder_feedback("Bob")
    d = final_feedback_to_log_value(fb)
    assert isinstance(d, dict)
    assert "decision" in d
    assert "technical_review" in d
    assert "soft_skills" in d
    assert "roadmap" in d


def test_format_dialogue_from_log() -> None:
    """format_dialogue_from_log produces dialogue text from session log."""
    log = SessionLog(
        participant_name="Alex",
        turns=[
            TurnRecord(turn_id=1, user_message="Hi", agent_message="Hello", internal_thoughts=""),
            TurnRecord(turn_id=2, user_message="Bye", agent_message="Goodbye", internal_thoughts=""),
        ],
    )
    text = format_dialogue_from_log(log)
    assert "Turn 1" in text
    assert "user: Hi" in text
    assert "assistant: Hello" in text
    assert "Turn 2" in text
    assert "user: Bye" in text
    assert "assistant: Goodbye" in text


def test_build_final_feedback_from_agents_uses_placeholder_when_mock_returns_empty() -> None:
    """When mock returns {}, build_final_feedback_from_agents returns placeholder-like feedback."""
    mock = MagicMock()
    mock.get_evaluator_feedback.return_value = "{}"
    mock.get_manager_decision.return_value = "{}"
    log = SessionLog(participant_name="Alex", turns=[])
    feedback, ev_raw, mg_raw = build_final_feedback_from_agents(mock, log, "Alex")
    assert ev_raw == "{}"
    assert mg_raw == "{}"
    assert feedback.decision.grade in ("Junior", "Middle", "Senior")
    assert 0 <= feedback.decision.confidence_score <= 100
