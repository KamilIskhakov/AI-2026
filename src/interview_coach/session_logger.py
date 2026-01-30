"""Session logger: interface and file implementation. No hardcoded paths."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Protocol

from interview_coach.feedback import _extract_json
from interview_coach.models import AgentThoughtsTurn, AgentsThoughtsLog, FinalThoughts, SessionLog, TurnRecord


class ISessionLogger(Protocol):
    """Interface for session logging (Interface Segregation)."""

    def start_session(self, participant_name: str) -> None:
        """Start a new session for the given participant."""
        ...

    def append_turn(
        self,
        turn_id: int,
        user_message: str,
        agent_message: str,
        internal_thoughts: str,
    ) -> None:
        """Append one dialogue turn."""
        ...

    def set_final_feedback(self, feedback: str | dict) -> None:
        """Set and persist final feedback."""
        ...

    def get_log(self) -> SessionLog:
        """Return current in-memory log."""
        ...

    def flush(self) -> None:
        """Persist current log to storage."""
        ...


class SessionLoggerBase(ABC):
    """Abstract base: storage-agnostic session log. Open/Closed: extend by storage type."""

    def __init__(self) -> None:
        self._log: SessionLog | None = None

    def start_session(self, participant_name: str) -> None:
        self._log = SessionLog(participant_name=participant_name, turns=[])

    def append_turn(
        self,
        turn_id: int,
        user_message: str,
        agent_message: str,
        internal_thoughts: str,
    ) -> None:
        if self._log is None:
            raise RuntimeError("Session not started; call start_session first")
        self._log.add_turn(
            turn_id=turn_id,
            user_message=user_message,
            agent_message=agent_message,
            internal_thoughts=internal_thoughts,
        )

    def set_final_feedback(self, feedback: str | dict) -> None:
        if self._log is None:
            raise RuntimeError("Session not started; call start_session first")
        self._log.final_feedback = feedback
        self.flush()

    def get_log(self) -> SessionLog:
        if self._log is None:
            raise RuntimeError("Session not started; call start_session first")
        return self._log

    @abstractmethod
    def flush(self) -> None:
        """Persist log to storage."""
        ...


class FileSessionLogger(SessionLoggerBase):
    """Writes SessionLog to a JSON file. Path injected (no hardcode)."""

    def __init__(self, log_path: Path) -> None:
        super().__init__()
        self._log_path = log_path

    def flush(self) -> None:
        if self._log is None:
            return
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_path.write_text(
            self._log.model_dump_json(indent=2, exclude_none=True, by_alias=True),
            encoding="utf-8",
        )


def create_file_session_logger(log_path: Path) -> FileSessionLogger:
    """Factory: create FileSessionLogger with given path (Dependency Inversion)."""
    return FileSessionLogger(log_path)


class IAgentsThoughtsLogger(Protocol):
    """Interface for logging only sub-agents' thoughts (separate file)."""

    def start_session(self, participant_name: str) -> None:
        ...

    def append_turn(
        self,
        turn_id: int,
        observer_thought: str,
        interviewer_thought: str,
        candidate_thought: str | None = None,
    ) -> None:
        ...

    def set_final_thoughts(self, evaluator_thought: str, manager_thought: str) -> None:
        """Set final Evaluator and Manager outputs (called at session end)."""
        ...

    def flush(self) -> None:
        ...


class FileAgentsThoughtsLogger:
    """Writes AgentsThoughtsLog to a separate JSON file. Path injected."""

    def __init__(self, thoughts_path: Path) -> None:
        self._path = thoughts_path
        self._log: AgentsThoughtsLog | None = None

    def start_session(self, participant_name: str) -> None:
        self._log = AgentsThoughtsLog(participant_name=participant_name, turns=[])

    def append_turn(
        self,
        turn_id: int,
        observer_thought: str,
        interviewer_thought: str,
        candidate_thought: str | None = None,
    ) -> None:
        if self._log is None:
            raise RuntimeError("Session not started; call start_session first")
        self._log.turns.append(
            AgentThoughtsTurn(
                turn_id=turn_id,
                observer=observer_thought,
                interviewer=interviewer_thought,
                candidate=candidate_thought or None,
            )
        )

    def set_final_thoughts(self, evaluator_thought: str, manager_thought: str) -> None:
        if self._log is None:
            raise RuntimeError("Session not started; call start_session first")
        evaluator = _extract_json(evaluator_thought or "") if evaluator_thought else None
        manager = _extract_json(manager_thought or "") if manager_thought else None
        self._log.final = FinalThoughts(
            evaluator=evaluator if evaluator is not None else (evaluator_thought or None),
            manager=manager if manager is not None else (manager_thought or None),
        )

    def flush(self) -> None:
        if self._log is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            self._log.model_dump_json(indent=2, exclude_none=True, by_alias=True),
            encoding="utf-8",
        )


def create_agents_thoughts_logger(thoughts_path: Path) -> FileAgentsThoughtsLogger:
    """Factory: create FileAgentsThoughtsLogger with given path."""
    return FileAgentsThoughtsLogger(thoughts_path)
