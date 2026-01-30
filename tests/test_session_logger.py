"""Tests for session logger: schema, append, final_feedback, flush."""

import json
from pathlib import Path

import pytest

from interview_coach.models import SessionLog, TurnRecord
from interview_coach.session_logger import FileAgentsThoughtsLogger, FileSessionLogger


def test_turn_record_schema() -> None:
    """TurnRecord has required fields and validation."""
    t = TurnRecord(turn_id=1, user_message="Hi", agent_message="Hello", internal_thoughts="[O]: ok")
    assert t.turn_id == 1
    assert t.user_message == "Hi"
    assert t.agent_message == "Hello"
    assert t.internal_thoughts == "[O]: ok"


def test_session_log_add_turn() -> None:
    """SessionLog.add_turn appends correctly."""
    log = SessionLog(participant_name="Alex", turns=[])
    log.add_turn(1, "Hello", "Hi", "[Observer]: New candidate.")
    assert len(log.turns) == 1
    assert log.turns[0].turn_id == 1
    assert log.turns[0].user_message == "Hello"
    assert log.turns[0].internal_thoughts == "[Observer]: New candidate."


def test_file_logger_start_append_flush(file_logger: FileSessionLogger, temp_log_path: Path) -> None:
    """FileSessionLogger: start_session, append_turn, flush produce valid JSON."""
    file_logger.start_session("Alex")
    file_logger.append_turn(1, "User said", "Agent said", "[Observer]: thought")
    file_logger.flush()

    raw = temp_log_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert data["participant_name"] == "Alex"
    assert len(data["turns"]) == 1
    assert data["turns"][0]["turn_id"] == 1
    assert data["turns"][0]["user_message"] == "User said"
    agent_msg = data["turns"][0].get("agent_visible_message") or data["turns"][0].get("agent_message")
    assert agent_msg == "Agent said"
    assert data["turns"][0]["internal_thoughts"] == "[Observer]: thought"
    assert "final_feedback" not in data or data["final_feedback"] is None


def test_file_logger_final_feedback(file_logger: FileSessionLogger, temp_log_path: Path) -> None:
    """set_final_feedback writes and flushes."""
    file_logger.start_session("Bob")
    file_logger.append_turn(1, "x", "y", "thoughts")
    file_logger.set_final_feedback("Hire. Strong candidate.")

    raw = temp_log_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert data["final_feedback"] == "Hire. Strong candidate."


def test_file_logger_append_without_start_raises(file_logger: FileSessionLogger) -> None:
    """append_turn without start_session raises."""
    with pytest.raises(RuntimeError, match="Session not started"):
        file_logger.append_turn(1, "a", "b", "c")


def test_file_logger_get_log_returns_session_log(file_logger: FileSessionLogger) -> None:
    """get_log returns SessionLog with correct participant and turns."""
    file_logger.start_session("Charlie")
    file_logger.append_turn(1, "u", "a", "t")
    log = file_logger.get_log()
    assert isinstance(log, SessionLog)
    assert log.participant_name == "Charlie"
    assert len(log.turns) == 1


def test_agents_thoughts_logger_final_thoughts(
    temp_thoughts_path: Path,
) -> None:
    """FileAgentsThoughtsLogger set_final_thoughts writes final.evaluator and final.manager."""
    logger = FileAgentsThoughtsLogger(temp_thoughts_path)
    logger.start_session("Alex")
    logger.append_turn(1, "observer thought", "interviewer thought")
    logger.set_final_thoughts("Evaluator: technical review.", "Manager: Hire.")
    logger.flush()

    raw = temp_thoughts_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert data["participant_name"] == "Alex"
    assert len(data["turns"]) == 1
    assert data["final"]["evaluator"] == "Evaluator: technical review."
    assert data["final"]["manager"] == "Manager: Hire."
