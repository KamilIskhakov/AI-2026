"""Pydantic models for session log and final feedback. Single responsibility: data shapes."""

from typing import Any, Optional

from pydantic import AliasChoices, BaseModel, Field


class Decision(BaseModel):
    """Verdict: Grade, Hiring Recommendation, Confidence Score."""

    grade: str = Field(..., description="Junior / Middle / Senior")
    hiring_recommendation: str = Field(..., description="Hire / No Hire / Strong Hire")
    confidence_score: int = Field(..., ge=0, le=100, description="0-100%")


class KnowledgeGapItem(BaseModel):
    """One topic where candidate had gaps; include correct answer."""

    topic: str = Field(..., description="Topic or question")
    correct_answer: str = Field(default="", description="Correct answer for learning")


class TechnicalReview(BaseModel):
    """Hard skills: confirmed and gaps."""

    confirmed_skills: list[str] = Field(default_factory=list)
    knowledge_gaps: list[KnowledgeGapItem] = Field(default_factory=list)


class SoftSkillsReview(BaseModel):
    """Soft skills: Clarity, Honesty, Engagement."""

    clarity: str = Field(default="", description="How clearly candidate expressed ideas")
    honesty: str = Field(default="", description="Whether candidate was honest or tried to dodge")
    engagement: str = Field(default="", description="Whether candidate asked follow-up questions")


class Roadmap(BaseModel):
    """Next steps: topics/technologies to improve."""

    next_steps: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list, description="Optional docs/articles")


class FinalFeedbackStructured(BaseModel):
    """Structured final feedback (TW.txt A-G)."""

    decision: Decision = Field(..., description="Verdict")
    technical_review: TechnicalReview = Field(default_factory=TechnicalReview)
    soft_skills: SoftSkillsReview = Field(default_factory=SoftSkillsReview)
    roadmap: Roadmap = Field(default_factory=Roadmap)


class TurnRecord(BaseModel):
    """One dialogue turn for the session log. Serialized as agent_visible_message per spec."""

    turn_id: int = Field(..., ge=1, description="Turn number")
    user_message: str = Field(default="", description="Candidate's message")
    agent_message: str = Field(
        default="",
        description="Interviewer's reply (visible to user)",
        serialization_alias="agent_visible_message",
        validation_alias=AliasChoices("agent_visible_message", "agent_message"),
    )
    internal_thoughts: str = Field(
        default="",
        description="[Observer]: ...\\n[Interviewer]: ... per agent, newline-separated",
    )


class AgentThoughtsTurn(BaseModel):
    """One turn: all sub-agents' outputs (for separate thoughts file)."""

    turn_id: int = Field(..., ge=1)
    observer: str = Field(default="", description="Observer's instruction for Interviewer")
    interviewer: str = Field(default="", description="Interviewer's reply to candidate (summary)")
    candidate: Optional[str] = Field(default=None, description="Candidate's message this turn")


class FinalThoughts(BaseModel):
    """Evaluator and Manager outputs at session end (parsed JSON when possible)."""

    evaluator: Optional[dict[str, Any] | str] = Field(
        default=None,
        description="Evaluator: technical_review, soft_skills, roadmap (object or raw string)",
    )
    manager: Optional[dict[str, Any] | str] = Field(
        default=None,
        description="Manager: decision (grade, hiring_recommendation, confidence_score) (object or raw string)",
    )


class AgentsThoughtsLog(BaseModel):
    """Separate JSON: only sub-agents' thoughts per turn + final Evaluator/Manager."""

    agents_used: list[str] = Field(
        default_factory=lambda: [
            "Observer (per turn: instruction for Interviewer)",
            "Interviewer (per turn: reply to candidate)",
            "Candidate (per turn: message to interviewer)",
            "Evaluator (final.evaluator: technical_review, soft_skills, roadmap)",
            "Manager (final.manager: grade, hiring_recommendation, confidence_score)",
        ],
        description="All sub-agents whose outputs are logged in this file",
    )
    participant_name: str = Field(..., description="Candidate name")
    turns: list[AgentThoughtsTurn] = Field(default_factory=list)
    final: Optional[FinalThoughts] = Field(
        default=None,
        description="Evaluator and Manager outputs; see final.evaluator and final.manager",
    )


class SessionLog(BaseModel):
    """Full session log schema. final_feedback as object for readable JSON."""

    participant_name: str = Field(..., description="Candidate name")
    turns: list[TurnRecord] = Field(default_factory=list, description="Dialogue turns")
    final_feedback: Optional[str | dict[str, Any]] = Field(
        default=None,
        description="Final feedback (dict or string); serialized as object for readable format",
    )

    def add_turn(
        self,
        turn_id: int,
        user_message: str,
        agent_message: str,
        internal_thoughts: str,
    ) -> None:
        """Append one turn. Idempotent by turn_id not enforced here (orchestrator responsibility)."""
        self.turns.append(
            TurnRecord(
                turn_id=turn_id,
                user_message=user_message,
                agent_message=agent_message,
                internal_thoughts=internal_thoughts,
            )
        )
