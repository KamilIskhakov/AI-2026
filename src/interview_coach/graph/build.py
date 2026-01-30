"""Build the interview LangGraph: StateGraph with nodes and conditional routing by phase."""

from typing import Any, Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from interview_coach.graph.state import InterviewGraphState
from interview_coach.graph import nodes as graph_nodes


def _route_from_start(state: InterviewGraphState) -> Literal["observer", "interviewer", "evaluator", "manager", "candidate"]:
    """Route from START by phase, skip_observer (turn), skip_evaluator (final)."""
    phase = state.get("phase") or "turn"
    if phase == "final":
        if state.get("skip_evaluator"):
            return "manager"
        return "evaluator"
    if phase == "candidate":
        return "candidate"
    if state.get("skip_observer"):
        return "interviewer"
    return "observer"


def compile_interview_graph(
    llm: Any,
    observer_system_prompt: str,
    interviewer_system_prompt: str,
    evaluator_system_prompt: str,
    manager_system_prompt: str,
    candidate_system_prompt: str,
    *,
    checkpointer: Any | None = None,
    interrupt_after: list[str] | None = None,
) -> Any:
    """
    Build and compile the interview StateGraph.
    Nodes: observer, interviewer, evaluator, manager, candidate.
    Routing from START by phase (turn/final/candidate) and skip_observer (turn only).
    """
    if checkpointer is None:
        checkpointer = MemorySaver()
    builder = StateGraph(InterviewGraphState)

    observer_node = graph_nodes.make_observer_node(llm, observer_system_prompt)
    interviewer_node = graph_nodes.make_interviewer_node(llm, interviewer_system_prompt)
    evaluator_node = graph_nodes.make_evaluator_node(llm, evaluator_system_prompt)
    manager_node = graph_nodes.make_manager_node(llm, manager_system_prompt)
    candidate_node = graph_nodes.make_candidate_node(llm, candidate_system_prompt)

    builder.add_node("observer", observer_node)
    builder.add_node("interviewer", interviewer_node)
    builder.add_node("evaluator", evaluator_node)
    builder.add_node("manager", manager_node)
    builder.add_node("candidate", candidate_node)

    builder.add_conditional_edges(START, _route_from_start)
    builder.add_edge("observer", "interviewer")
    builder.add_edge("interviewer", END)
    builder.add_edge("evaluator", "manager")
    builder.add_edge("manager", END)
    builder.add_edge("candidate", END)

    return builder.compile(
        checkpointer=checkpointer,
        interrupt_after=interrupt_after or [],
    )
