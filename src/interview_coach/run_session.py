"""
Run interview session: start session, loop turns, optional final feedback.
Uses config and injected logger/reply_provider (no hardcode).
"""

from typing import Callable

from interview_coach.config import get_settings
from interview_coach.feedback import (
    build_final_feedback_from_agents,
    build_placeholder_feedback,
    final_feedback_to_log_value,
)
from interview_coach.models import SessionLog
from interview_coach.prompts import InterviewContext
from interview_coach.reply_provider import create_reply_provider_from_settings
from interview_coach.session_logger import (
    create_agents_thoughts_logger,
    create_file_session_logger,
)
from interview_coach.orchestration import run_one_turn


def default_termination_check(phrase: str, user_message: str) -> bool:
    """Check if user message contains any termination phrase (comma-separated, case-insensitive)."""
    msg = user_message.strip().lower()
    for p in phrase.split(","):
        if p.strip().lower() in msg:
            return True
    return False


def run_session(
    participant_name: str,
    position: str,
    grade: str,
    experience: str,
    *,
    log_path: None = None,
    agents_thoughts_path: None = None,
    termination_phrase: None = None,
    max_turns: int | None = None,
    reply_provider: None = None,
):
    """
    Generator: run interview session. Yields (agent_message) after each turn; caller sends next user_message.
    Paths and phrases from settings unless overridden. reply_provider injected for tests (no API call).
    """
    settings = get_settings()
    path = log_path if log_path is not None else settings.interview_log_path
    thoughts_path = agents_thoughts_path if agents_thoughts_path is not None else settings.agents_thoughts_path
    phrase = termination_phrase if termination_phrase is not None else settings.termination_phrase
    max_turns = max_turns if max_turns is not None else settings.interview_max_turns

    logger = create_file_session_logger(path)
    logger.start_session(participant_name)
    thoughts_logger = create_agents_thoughts_logger(thoughts_path)
    thoughts_logger.start_session(participant_name)

    if reply_provider is None:
        context = InterviewContext(
            position=position,
            grade=grade,
            experience=experience,
            participant_name=participant_name,
        )
        reply_provider = create_reply_provider_from_settings(settings, context)

    is_term: Callable[[str], bool] = lambda msg: default_termination_check(phrase, msg)
    chat_history: list[dict] = []
    turn_id = 0

    while turn_id < max_turns:
        turn_id += 1
        user_message = yield
        if not user_message:
            break
        agent_message, should_stop = run_one_turn(
            turn_id=turn_id,
            user_message=user_message,
            chat_history=chat_history,
            reply_provider=reply_provider,
            logger=logger,
            is_termination_phrase=is_term,
            thoughts_logger=thoughts_logger,
        )
        chat_history.append({"role": "user", "content": user_message})
        chat_history.append({"role": "assistant", "content": agent_message})
        yield agent_message
        if should_stop:
            break

    session_log = logger.get_log()
    feedback, evaluator_raw, manager_raw = build_final_feedback_from_agents(
        reply_provider, session_log, participant_name
    )
    logger.set_final_feedback(final_feedback_to_log_value(feedback))
    thoughts_logger.set_final_thoughts(evaluator_raw, manager_raw)
    thoughts_logger.flush()
    return logger.get_log()


def run_session_sync(
    participant_name: str,
    position: str,
    grade: str,
    experience: str,
    user_messages: list[str],
    *,
    log_path: None = None,
    agents_thoughts_path: None = None,
    termination_phrase: None = None,
    reply_provider: None = None,
) -> SessionLog | None:
    """
    Run session with a fixed list of user messages (e.g. from file for Part 2).
    Returns final SessionLog. reply_provider optional for tests.
    """
    gen = run_session(
        participant_name, position, grade, experience,
        log_path=log_path,
        agents_thoughts_path=agents_thoughts_path,
        termination_phrase=termination_phrase,
        reply_provider=reply_provider,
    )
    next(gen)
    for msg in user_messages:
        try:
            gen.send(msg)
        except StopIteration as e:
            return e.value
        try:
            next(gen)
        except StopIteration as e:
            return e.value
    try:
        gen.send(None)
    except StopIteration as e:
        return e.value
    return None


def run_session_sync_with_candidate_agent(
    participant_name: str,
    position: str,
    grade: str,
    experience: str,
    candidate_hints: list[str],
    *,
    use_literal_hints: bool = True,
    log_path: None = None,
    agents_thoughts_path: None = None,
    termination_phrase: None = None,
    max_turns: int = 50,
    reply_provider: None = None,
) -> SessionLog | None:
    """
    Run session with Candidate sub-agent playing the candidate (for tests/simulation).
    candidate_hints: only initial message(s), e.g. intro; after that the candidate continues on its own.
    use_literal_hints: if True use hints as exact user_message for initial turn(s); if False generate via LLM.
    After initial hints, get_candidate_reply(..., hint=None) is used until termination phrase or max_turns.
    """
    settings = get_settings()
    phrase = termination_phrase if termination_phrase is not None else settings.termination_phrase
    is_term: Callable[[str], bool] = lambda msg: default_termination_check(phrase, msg)

    if not candidate_hints:
        return run_session_sync(
            participant_name, position, grade, experience, [],
            log_path=log_path,
            agents_thoughts_path=agents_thoughts_path,
            termination_phrase=termination_phrase,
            reply_provider=reply_provider,
        )
    if reply_provider is None:
        context = InterviewContext(
            position=position,
            grade=grade,
            experience=experience,
            participant_name=participant_name,
        )
        reply_provider = create_reply_provider_from_settings(settings, context)
    gen = run_session(
        participant_name, position, grade, experience,
        log_path=log_path,
        agents_thoughts_path=agents_thoughts_path,
        termination_phrase=termination_phrase,
        max_turns=max_turns,
        reply_provider=reply_provider,
    )
    next(gen)
    chat_history: list[dict] = []
    agent_message = ""

    for i, hint in enumerate(candidate_hints):
        user_msg = hint if use_literal_hints else reply_provider.get_candidate_reply(
            agent_message if i > 0 else "", chat_history, hint
        )
        try:
            agent_message = gen.send(user_msg)
        except StopIteration as e:
            return e.value
        chat_history.append({"role": "user", "content": user_msg})
        chat_history.append({"role": "assistant", "content": agent_message})
        try:
            next(gen)
        except StopIteration as e:
            return e.value

    for _ in range(max_turns - len(candidate_hints)):
        user_msg = reply_provider.get_candidate_reply(agent_message, chat_history, None)
        if not (user_msg or "").strip():
            break
        try:
            agent_message = gen.send(user_msg)
        except StopIteration as e:
            return e.value
        chat_history.append({"role": "user", "content": user_msg})
        chat_history.append({"role": "assistant", "content": agent_message})
        try:
            next(gen)
        except StopIteration as e:
            return e.value

    try:
        gen.send(None)
    except StopIteration as e:
        return e.value
    return None
