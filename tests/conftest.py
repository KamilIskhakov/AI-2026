"""Pytest fixtures: temp paths and logger instances. No hardcoded paths in tests."""

import tempfile
from pathlib import Path

import pytest

from interview_coach.session_logger import FileSessionLogger


@pytest.fixture
def temp_log_path() -> Path:
    """Temporary path for session log (isolated per test)."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = Path(f.name)
    yield path
    if path.exists():
        path.unlink(missing_ok=True)


@pytest.fixture
def temp_thoughts_path(temp_log_path: Path) -> Path:
    """Temporary path for agents thoughts JSON (same dir as log, isolated per test)."""
    path = temp_log_path.with_name("interview_agents_thoughts.json")
    yield path
    if path.exists():
        path.unlink(missing_ok=True)


@pytest.fixture
def file_logger(temp_log_path: Path) -> FileSessionLogger:
    """FileSessionLogger with temp path."""
    return FileSessionLogger(temp_log_path)
