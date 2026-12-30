"""Data models for the AI Technical Interview Simulator."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Question:
    id: str
    role: str
    topic: str
    difficulty: str  # "easy" | "medium" | "hard"
    prompt: str
    key_concepts: list[str]
    concept_keywords: dict[str, list[str]]
    follow_ups: list[str]
    hints: list[str]
    ideal_outline: str
    supports_code: bool = False
    expected_complexity: str = ""
    code_language: str = "python"
    entry_point: str = ""
    starter_code: str = ""
    test_cases: list[dict[str, Any]] = field(default_factory=list)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "prompt": self.prompt,
            "supports_code": self.supports_code,
            "code_language": self.code_language,
            "entry_point": self.entry_point,
            "starter_code": self.starter_code,
            "test_case_count": len(self.test_cases),
            "total_hints": len(self.hints),
        }


@dataclass
class RubricScores:
    accuracy: float
    depth: float
    problem_solving: float
    clarity: float

    @property
    def overall(self) -> float:
        weighted = (
            self.accuracy * 0.35
            + self.depth * 0.25
            + self.problem_solving * 0.25
            + self.clarity * 0.15
        )
        return round(max(0.0, min(10.0, weighted)), 2)

    def to_dict(self) -> dict[str, float]:
        return {
            "accuracy": round(self.accuracy, 2),
            "depth": round(self.depth, 2),
            "problem_solving": round(self.problem_solving, 2),
            "clarity": round(self.clarity, 2),
            "overall": self.overall,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RubricScores:
        return cls(
            accuracy=float(data.get("accuracy", 0.0)),
            depth=float(data.get("depth", 0.0)),
            problem_solving=float(data.get("problem_solving", 0.0)),
            clarity=float(data.get("clarity", 0.0)),
        )


@dataclass
class TurnEvaluation:
    scores: RubricScores
    matched_concepts: list[str]
    missing_concepts: list[str]
    feedback: str
    strengths: list[str]
    improvements: list[str]
    ideal_outline: str
    evaluator_mode: str
    follow_up_question: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "scores": self.scores.to_dict(),
            "matched_concepts": self.matched_concepts,
            "missing_concepts": self.missing_concepts,
            "feedback": self.feedback,
            "strengths": self.strengths,
            "improvements": self.improvements,
            "ideal_outline": self.ideal_outline,
            "evaluator_mode": self.evaluator_mode,
            "follow_up_question": self.follow_up_question,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TurnEvaluation:
        return cls(
            scores=RubricScores.from_dict(data.get("scores", {})),
            matched_concepts=list(data.get("matched_concepts", [])),
            missing_concepts=list(data.get("missing_concepts", [])),
            feedback=str(data.get("feedback", "")),
            strengths=list(data.get("strengths", [])),
            improvements=list(data.get("improvements", [])),
            ideal_outline=str(data.get("ideal_outline", "")),
            evaluator_mode=str(data.get("evaluator_mode", "offline-heuristic")),
            follow_up_question=data.get("follow_up_question"),
        )


@dataclass
class InterviewTurn:
    turn_index: int
    question_id: str
    topic: str
    difficulty: str
    question_text: str
    is_follow_up: bool
    parent_question_id: str | None
    answer_text: str
    code_text: str
    hints_used: int
    elapsed_seconds: int
    skipped: bool
    evaluation: TurnEvaluation
    timestamp: str = field(default_factory=utc_now_iso)
    code_test_results: dict[str, Any] | None = None
    input_mode: str = "text"  # "text" | "voice" | "mixed"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["evaluation"] = self.evaluation.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InterviewTurn:
        return cls(
            turn_index=int(data["turn_index"]),
            question_id=str(data["question_id"]),
            topic=str(data["topic"]),
            difficulty=str(data["difficulty"]),
            question_text=str(data["question_text"]),
            is_follow_up=bool(data.get("is_follow_up", False)),
            parent_question_id=data.get("parent_question_id"),
            answer_text=str(data.get("answer_text", "")),
            code_text=str(data.get("code_text", "")),
            hints_used=int(data.get("hints_used", 0)),
            elapsed_seconds=int(data.get("elapsed_seconds", 0)),
            skipped=bool(data.get("skipped", False)),
            evaluation=TurnEvaluation.from_dict(data.get("evaluation", {})),
            timestamp=str(data.get("timestamp", utc_now_iso())),
            code_test_results=data.get("code_test_results"),
            input_mode=str(data.get("input_mode", "text")),
        )


@dataclass
class PendingQuestion:
    question_id: str
    topic: str
    difficulty: str
    prompt: str
    is_follow_up: bool = False
    parent_question_id: str | None = None
    supports_code: bool = False
    hints_revealed: list[str] = field(default_factory=list)
    total_hints: int = 0
    code_language: str = "python"
    entry_point: str = ""
    starter_code: str = ""
    test_case_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PendingQuestion:
        return cls(
            question_id=str(data["question_id"]),
            topic=str(data["topic"]),
            difficulty=str(data["difficulty"]),
            prompt=str(data["prompt"]),
            is_follow_up=bool(data.get("is_follow_up", False)),
            parent_question_id=data.get("parent_question_id"),
            supports_code=bool(data.get("supports_code", False)),
            hints_revealed=list(data.get("hints_revealed", [])),
            total_hints=int(data.get("total_hints", 0)),
            code_language=str(data.get("code_language", "python")),
            entry_point=str(data.get("entry_point", "")),
            starter_code=str(data.get("starter_code", "")),
            test_case_count=int(data.get("test_case_count", 0)),
        )


@dataclass
class InterviewSession:
    session_id: str
    candidate_name: str
    role: str
    level: str
    target_questions: int
    current_difficulty: str
    status: str  # "active" | "completed"
    evaluator_mode: str
    created_at: str = field(default_factory=utc_now_iso)
    completed_at: str | None = None
    turns: list[InterviewTurn] = field(default_factory=list)
    pending_question: PendingQuestion | None = None
    asked_question_ids: list[str] = field(default_factory=list)
    followup_used_for: list[str] = field(default_factory=list)
    summary: dict[str, Any] | None = None
    voice_log: list[dict[str, Any]] = field(default_factory=list)
    question_plan: list[str] = field(default_factory=list)
    planned_theory_count: int = 0
    planned_coding_count: int = 0

    @property
    def core_questions_answered(self) -> int:
        return sum(1 for t in self.turns if not t.is_follow_up)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "candidate_name": self.candidate_name,
            "role": self.role,
            "level": self.level,
            "target_questions": self.target_questions,
            "core_questions_answered": self.core_questions_answered,
            "current_difficulty": self.current_difficulty,
            "status": self.status,
            "evaluator_mode": self.evaluator_mode,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "turns": [t.to_dict() for t in self.turns],
            "pending_question": self.pending_question.to_dict() if self.pending_question else None,
            "asked_question_ids": list(self.asked_question_ids),
            "followup_used_for": list(self.followup_used_for),
            "summary": self.summary,
            "voice_log": list(self.voice_log),
            "question_plan": list(self.question_plan),
            "planned_theory_count": self.planned_theory_count,
            "planned_coding_count": self.planned_coding_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InterviewSession:
        pending = data.get("pending_question")
        return cls(
            session_id=str(data["session_id"]),
            candidate_name=str(data.get("candidate_name", "Candidate")),
            role=str(data.get("role", "software_engineer")),
            level=str(data.get("level", "mid")),
            target_questions=int(data.get("target_questions", 5)),
            current_difficulty=str(data.get("current_difficulty", "medium")),
            status=str(data.get("status", "active")),
            evaluator_mode=str(data.get("evaluator_mode", "offline-heuristic")),
            created_at=str(data.get("created_at", utc_now_iso())),
            completed_at=data.get("completed_at"),
            turns=[InterviewTurn.from_dict(t) for t in data.get("turns", [])],
            pending_question=PendingQuestion.from_dict(pending) if pending else None,
            asked_question_ids=list(data.get("asked_question_ids", [])),
            followup_used_for=list(data.get("followup_used_for", [])),
            summary=data.get("summary"),
            voice_log=list(data.get("voice_log", [])),
            question_plan=list(data.get("question_plan", [])),
            planned_theory_count=int(data.get("planned_theory_count", 0)),
            planned_coding_count=int(data.get("planned_coding_count", 0)),
        )
