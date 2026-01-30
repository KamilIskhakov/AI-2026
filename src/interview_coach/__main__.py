"""CLI entry point: run interview session. All config from env (no hardcode)."""

import argparse
import json
import sys
from pathlib import Path

from interview_coach.config import get_settings
from interview_coach.run_session import (
    run_session,
    run_session_sync_with_candidate_agent,
)
from interview_coach.reply_provider import create_reply_provider_from_settings
from interview_coach.prompts import InterviewContext


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multi-Agent Interview Coach")
    parser.add_argument(
        "--participant",
        default="",
        help="Participant name (or set PARTICIPANT_NAME env)",
    )
    parser.add_argument(
        "--position",
        default="",
        help="Position (or set POSITION env)",
    )
    parser.add_argument(
        "--grade",
        default="",
        help="Grade: Junior / Middle / Senior (or set GRADE env)",
    )
    parser.add_argument(
        "--experience",
        default="",
        help="Experience description (or set EXPERIENCE env)",
    )
    parser.add_argument(
        "--scenario",
        type=Path,
        default=None,
        help="Path to scenario JSON: participant_name, position, grade, experience, use_candidate_agent: true, candidate_hints",
    )
    parser.add_argument(
        "--log-path",
        type=Path,
        default=None,
        help="Path for interview_log.json (default from INTERVIEW_LOG_PATH)",
    )
    parser.add_argument(
        "--agents-thoughts-path",
        type=Path,
        default=None,
        help="Path for sub-agents thoughts JSON (default from INTERVIEW_AGENTS_THOUGHTS_PATH or interview_agents_thoughts.json)",
    )
    return parser.parse_args()


def _get_param(value: str, env_key: str) -> str:
    import os
    return value.strip() or os.environ.get(env_key, "").strip()


def main() -> int:
    args = _parse_args()
    settings = get_settings()

    if not (settings.mistral_api_key or "").strip():
        print("API key is empty. Set MISTRAL_API_KEY (or OPENAI_API_KEY) in .env (see .env.example, docs/FREE_APIS.md).", file=sys.stderr)
        return 1

    if args.scenario is not None:
        data = json.loads(args.scenario.read_text(encoding="utf-8"))
        participant_name = data.get("participant_name", "")
        position = data.get("position", "")
        grade = data.get("grade", "")
        experience = data.get("experience", "")
        if not all([participant_name, position, grade, experience]):
            print("Scenario must have participant_name, position, grade, experience.", file=sys.stderr)
            return 1
        log_path = args.log_path or settings.interview_log_path
        agents_thoughts_path = args.agents_thoughts_path or settings.agents_thoughts_path
        max_turns = data.get("max_turns") or settings.interview_max_turns
        termination_phrase_override = data.get("termination_phrase") or None
        min_candidate_exchanges = data.get("min_candidate_exchanges") or settings.default_min_candidate_exchanges
        candidate_instructions = data.get("candidate_instructions", "").strip()
        context = InterviewContext(
            position=position,
            grade=grade,
            experience=experience,
            participant_name=participant_name,
            min_candidate_exchanges=min_candidate_exchanges,
            candidate_instructions=candidate_instructions,
        )
        reply_provider = create_reply_provider_from_settings(settings, context)
        if not data.get("use_candidate_agent", False):
            print("Scenario must have use_candidate_agent: true. Only sub-agent interaction is supported.", file=sys.stderr)
            return 1
        candidate_hints = data.get("candidate_hints", [])
        use_literal_hints = data.get("use_literal_hints", True)
        result = run_session_sync_with_candidate_agent(
            participant_name, position, grade, experience,
            candidate_hints=candidate_hints,
            use_literal_hints=use_literal_hints,
            log_path=log_path,
            agents_thoughts_path=agents_thoughts_path,
            termination_phrase=termination_phrase_override,
            max_turns=max_turns,
            reply_provider=reply_provider,
        )
        if result is None:
            return 1
        print(f"Log saved to {log_path}", file=sys.stderr)
        print(f"Agents thoughts saved to {agents_thoughts_path}", file=sys.stderr)
        return 0

    participant_name = _get_param(args.participant, "PARTICIPANT_NAME") or settings.default_participant_name
    position = _get_param(args.position, "POSITION") or settings.default_position
    grade = _get_param(args.grade, "GRADE") or settings.default_grade
    experience = _get_param(args.experience, "EXPERIENCE") or settings.default_experience

    log_path = args.log_path or settings.interview_log_path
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
        reply_provider=reply_provider,
    )
    next(gen)
    print("Interview started. Type message and press Enter. To finish, say:", settings.termination_phrase)
    try:
        while True:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            try:
                agent_message = gen.send(user_input)
            except StopIteration as e:
                log = e.value
                print(f"Session ended. Log: {log_path}")
                break
            print("Interviewer:", agent_message)
            try:
                next(gen)
            except StopIteration as e:
                log = e.value
                print(f"Session ended. Log: {log_path}")
                break
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
