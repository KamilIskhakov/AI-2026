"""Final feedback generation: structured output (TW.txt A-G). No hardcoded content."""

import json
import re
from typing import Any, Protocol

from interview_coach.models import (
    Decision,
    FinalFeedbackStructured,
    KnowledgeGapItem,
    Roadmap,
    SessionLog,
    SoftSkillsReview,
    TechnicalReview,
)


def _extract_json(text: str) -> dict[str, Any] | None:
    """Extract first JSON object from text (handles markdown code blocks)."""
    if not (text or "").strip():
        return None
    s = text.strip()
    for pattern in (r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", r"(\{[\s\S]*\})"):
        m = re.search(pattern, s)
        if m:
            try:
                return json.loads(m.group(1))
            except (json.JSONDecodeError, IndexError):
                continue
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        return None


def format_dialogue_from_log(session_log: SessionLog) -> str:
    """Format session turns as dialogue text for Evaluator/Manager input."""
    lines = []
    for t in session_log.turns:
        lines.append(f"Turn {t.turn_id}")
        lines.append(f"user: {t.user_message}")
        lines.append(f"assistant: {t.agent_message}")
    return "\n".join(lines) if lines else "(no dialogue)"


def build_final_feedback_from_agents(
    reply_provider: "IReplyProviderForFeedback",
    session_log: SessionLog,
    participant_name: str,
) -> tuple[FinalFeedbackStructured, str, str]:
    """
    Call Evaluator then Manager, parse JSON, return (feedback, evaluator_raw, manager_raw).
    On parse failure returns placeholder feedback but still returns raw strings for thoughts log.
    """
    dialogue_text = format_dialogue_from_log(session_log)
    evaluator_raw = reply_provider.get_evaluator_feedback(dialogue_text)
    manager_raw = reply_provider.get_manager_decision(dialogue_text, evaluator_raw)

    decision = Decision(grade="Junior", hiring_recommendation="No Hire", confidence_score=50)
    technical_review = TechnicalReview(confirmed_skills=[], knowledge_gaps=[])
    soft_skills = SoftSkillsReview(clarity="", honesty="", engagement="")
    roadmap = Roadmap(next_steps=[], links=[])

    ev = _extract_json(evaluator_raw)
    if ev:
        if "technical_review" in ev and isinstance(ev["technical_review"], dict):
            tr = ev["technical_review"]
            technical_review = TechnicalReview(
                confirmed_skills=tr.get("confirmed_skills") or [],
                knowledge_gaps=[
                    KnowledgeGapItem(topic=x.get("topic", ""), correct_answer=x.get("correct_answer", ""))
                    for x in (tr.get("knowledge_gaps") or [])
                    if isinstance(x, dict)
                ],
            )
        if "soft_skills" in ev and isinstance(ev["soft_skills"], dict):
            ss = ev["soft_skills"]
            soft_skills = SoftSkillsReview(
                clarity=ss.get("clarity", ""),
                honesty=ss.get("honesty", ""),
                engagement=ss.get("engagement", ""),
            )
        if "roadmap" in ev and isinstance(ev["roadmap"], dict):
            rm = ev["roadmap"]
            roadmap = Roadmap(
                next_steps=rm.get("next_steps") or [],
                links=rm.get("links") or [],
            )

    mg = _extract_json(manager_raw)
    if mg and "decision" in mg and isinstance(mg["decision"], dict):
        d = mg["decision"]
        confidence = int(d.get("confidence_score", 50))
        decision = Decision(
            grade=str(d.get("grade", "Junior")),
            hiring_recommendation=str(d.get("hiring_recommendation", "No Hire")),
            confidence_score=min(100, max(0, confidence)),
        )

    feedback = FinalFeedbackStructured(
        decision=decision,
        technical_review=technical_review,
        soft_skills=soft_skills,
        roadmap=roadmap,
    )
    return feedback, evaluator_raw, manager_raw


class IReplyProviderForFeedback(Protocol):
    """Minimal protocol for feedback builder (get_evaluator_feedback, get_manager_decision)."""

    def get_evaluator_feedback(self, dialogue_text: str) -> str:
        ...

    def get_manager_decision(self, dialogue_text: str, evaluator_output: str) -> str:
        ...


def build_placeholder_feedback(participant_name: str) -> FinalFeedbackStructured:
    """Placeholder when LLM feedback is not yet generated (e.g. for tests)."""
    return FinalFeedbackStructured(
        decision=Decision(
            grade="Junior",
            hiring_recommendation="No Hire",
            confidence_score=50,
        ),
        technical_review=TechnicalReview(
            confirmed_skills=[],
            knowledge_gaps=[],
        ),
        soft_skills=SoftSkillsReview(
            clarity="",
            honesty="",
            engagement="",
        ),
        roadmap=Roadmap(next_steps=[], links=[]),
    )


def final_feedback_to_log_value(feedback: FinalFeedbackStructured) -> dict[str, Any]:
    """Convert structured feedback to JSON-serializable dict for log."""
    return feedback.model_dump(exclude_none=True)
