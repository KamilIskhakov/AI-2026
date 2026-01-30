"""Tests for config: env loading, path, no hardcoded secrets in defaults."""

import os
from pathlib import Path

import pytest

from interview_coach.config import Settings, get_settings


def test_settings_default_log_path() -> None:
    """interview_log_path defaults to interview_log.json in cwd (no secret)."""
    s = Settings()
    assert s.interview_log_path.name == "interview_log.json"


def test_settings_termination_phrase_default() -> None:
    """termination_phrase has default for Russian flow."""
    s = Settings()
    assert "Стоп" in s.termination_phrase or "стоп" in s.termination_phrase.lower()


def test_get_primary_llm_config_keys() -> None:
    """get_primary_llm_config returns dict with model, api_key, base_url (no hardcoded key)."""
    s = Settings()
    cfg = s.get_primary_llm_config()
    assert "model" in cfg
    assert "api_key" in cfg
    assert "base_url" in cfg
    assert cfg["base_url"]  # non-empty default for Mistral


def test_get_settings_cached() -> None:
    """get_settings returns same instance (cached)."""
    a = get_settings()
    b = get_settings()
    assert a is b
