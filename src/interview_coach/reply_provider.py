"""Reply provider: LangGraph-based IReplyProvider. Uses config (no hardcode)."""

from typing import Any

from interview_coach.orchestration import IReplyProvider
from interview_coach.prompts import InterviewContext


def create_reply_provider_from_settings(settings: Any, context: InterviewContext) -> IReplyProvider:
    """Factory: build LangGraphReplyProvider from Settings and InterviewContext (Dependency Inversion)."""
    from interview_coach.graph.build import compile_interview_graph
    from interview_coach.langgraph_reply_provider import LangGraphReplyProvider
    from interview_coach.llm_config import create_chat_openai_from_settings
    from interview_coach.prompts import (
        candidate_system_prompt,
        evaluator_system_prompt,
        interviewer_system_prompt,
        manager_system_prompt,
        observer_system_prompt,
    )

    llm = create_chat_openai_from_settings(settings)
    graph = compile_interview_graph(
        llm,
        observer_system_prompt(context),
        interviewer_system_prompt(context),
        evaluator_system_prompt(context),
        manager_system_prompt(context),
        candidate_system_prompt(context),
        interrupt_after=["observer"],
    )
    return LangGraphReplyProvider(graph)
