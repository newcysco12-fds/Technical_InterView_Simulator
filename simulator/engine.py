"""Core interview orchestration engine."""

from __future__ import annotations

import random
import uuid
from typing import Any

from .analytics import compute_analytics
from .code_runner import run_code_with_tests, run_python_code
from .llm_provider import OfflineHeuristicEvaluator, BaseLLMProvider, create_default_evaluator
from .models import (
    InterviewSession,
    InterviewTurn,
    PendingQuestion,
    Question,
    utc_now_iso,
)
from .question_bank import (
    DIFFICULTY_ORDER,
    LEVEL_TO_INITIAL_DIFFICULTY,
    ROLES,
    get_question_by_id,
    get_questions_for_role,
)
from .storage import SessionStorage


class InterviewEngine:
    """Manages interview sessions, adaptive difficulty, follow-ups, scoring, and reports."""

    def __init__(
        self,
        storage: SessionStorage | None = None,
        evaluator: OfflineHeuristicEvaluator | BaseLLMProvider | None = None,
    ) -> None:
        self.storage = storage or SessionStorage()
        self.evaluator = evaluator or create_default_evaluator()

    @property
    def evaluator_mode(self) -> str:
        return self.evaluator.mode_name

    def start_session(
        self,
        candidate_name: str = "Candidate",
        role: str = "software_engineer",
        level: str = "mid",
        target_questions: int = 5,
    ) -> InterviewSession:
        candidate_name = (candidate_name or "Candidate").strip()[:60]
        if role not in ROLES:
            role = "software_engineer"
        level = level if level in LEVEL_TO_INITIAL_DIFFICULTY else "mid"
        role_pool = get_questions_for_role(role)
        target_questions = max(1, min(int(target_questions), len(role_pool)))

        plan, theory_count, coding_count = self._build_question_plan(role_pool, target_questions)

        initial_difficulty = LEVEL_TO_INITIAL_DIFFICULTY[level]
        session = InterviewSession(
            session_id=uuid.uuid4().hex[:12],
            candidate_name=candidate_name,
            role=role,
            level=level,
            target_questions=target_questions,
            current_difficulty=initial_difficulty,
            status="active",
            evaluator_mode=self.evaluator_mode,
            question_plan=plan,
            planned_theory_count=theory_count,
            planned_coding_count=coding_count,
        )
        next_q = self._select_next_question(session)
        if next_q is None:
            session.status = "completed"
            session.completed_at = utc_now_iso()
            session.summary = self._build_summary(session)
        else:
            session.asked_question_ids.append(next_q.id)
            session.pending_question = self._to_pending(next_q)

        self.storage.save(session)
        return session

    def get_session(self, session_id: str) -> InterviewSession | None:
        return self.storage.load(session_id)

    def reveal_hint(self, session_id: str) -> tuple[InterviewSession, str | None]:
        session = self._require_active_session(session_id)
        pending = session.pending_question
        if pending is None or pending.is_follow_up:
            return session, None
        question = get_question_by_id(pending.question_id)
        if question is None:
            return session, None
        idx = len(pending.hints_revealed)
        if idx >= len(question.hints):
            return session, None
        hint = question.hints[idx]
        pending.hints_revealed.append(hint)
        self.storage.save(session)
        return session, hint

    def run_code(
        self,
        code_text: str,
        question_id: str | None = None,
        stdin_text: str = "",
        run_tests: bool = True,
    ) -> dict[str, Any]:
        """Run candidate Python code in an isolated subprocess (with unit tests when available)."""
        if run_tests and question_id:
            question = get_question_by_id(question_id)
            if question and question.code_language == "python" and question.test_cases and question.entry_point:
                return run_code_with_tests(
                    code=code_text,
                    entry_point=question.entry_point,
                    test_cases=question.test_cases,
                )
        return run_python_code(code=code_text, stdin_text=stdin_text)

    def append_voice_event(
        self,
        session_id: str,
        speaker: str,
        text: str,
        source: str = "stt",
    ) -> InterviewSession:
        """Persist a spoken/transcribed voice line from either interviewer or candidate."""
        session = self.storage.load(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")
        clean_text = (text or "").strip()[:2000]
        if not clean_text:
            return session
        clean_speaker = "interviewer" if speaker == "interviewer" else "candidate"
        clean_source = source if source in ("stt", "tts") else "stt"
        session.voice_log.append(
            {
                "speaker": clean_speaker,
                "text": clean_text,
                "source": clean_source,
                "timestamp": utc_now_iso(),
            }
        )
        session.voice_log = session.voice_log[-100:]
        self.storage.save(session)
        return session

    def get_analytics(
        self,
        candidate_filter: str = "",
        role_filter: str = "",
    ) -> dict[str, Any]:
        sessions: list[InterviewSession] = []
        for meta in self.storage.list_sessions():
            try:
                loaded = self.storage.load(meta["session_id"])
                if loaded is not None:
                    sessions.append(loaded)
            except (OSError, ValueError, KeyError):
                continue
        return compute_analytics(
            sessions=sessions,
            candidate_filter=candidate_filter,
            role_filter=role_filter,
        )

    def submit_answer(
        self,
        session_id: str,
        answer_text: str = "",
        code_text: str = "",
        elapsed_seconds: int = 0,
        skipped: bool = False,
        code_test_results: dict[str, Any] | None = None,
        input_mode: str = "text",
    ) -> tuple[InterviewSession, InterviewTurn]:
        session = self._require_active_session(session_id)
        pending = session.pending_question
        if pending is None:
            raise ValueError("No pending question in this session.")

        question = get_question_by_id(pending.question_id)
        if question is None:
            raise ValueError(f"Unknown question_id: {pending.question_id}")

        # Auto-run coding tests if candidate submitted Python code for a testable question
        if (
            not skipped
            and code_test_results is None
            and code_text.strip()
            and question.code_language == "python"
            and question.test_cases
            and question.entry_point
        ):
            code_test_results = run_code_with_tests(
                code=code_text,
                entry_point=question.entry_point,
                test_cases=question.test_cases,
            )

        max_followups = max(1, session.target_questions // 2)
        allow_follow_up = (
            not skipped
            and not pending.is_follow_up
            and not question.supports_code
            and question.id not in session.followup_used_for
            and len(session.followup_used_for) < max_followups
            and len(answer_text.split()) >= 12
        )

        evaluation = self.evaluator.evaluate(
            question=question,
            question_text=pending.prompt,
            answer_text=answer_text,
            code_text=code_text,
            hints_used=len(pending.hints_revealed),
            skipped=skipped,
            is_follow_up=pending.is_follow_up,
            allow_follow_up=allow_follow_up,
            code_test_results=code_test_results,
        )

        clean_mode = input_mode if input_mode in ("text", "voice", "mixed", "code") else "text"
        turn = InterviewTurn(
            turn_index=len(session.turns) + 1,
            question_id=pending.question_id,
            topic=pending.topic,
            difficulty=pending.difficulty,
            question_text=pending.prompt,
            is_follow_up=pending.is_follow_up,
            parent_question_id=pending.parent_question_id,
            answer_text=answer_text.strip(),
            code_text=code_text.rstrip(),
            hints_used=len(pending.hints_revealed),
            elapsed_seconds=max(0, int(elapsed_seconds)),
            skipped=skipped,
            evaluation=evaluation,
            code_test_results=code_test_results,
            input_mode=clean_mode,
        )
        session.turns.append(turn)

        # Adaptive difficulty update after each non-follow-up turn
        if not pending.is_follow_up:
            self._adapt_difficulty(session, evaluation.scores.overall)

        # Decide next step: follow-up, next core question, or complete
        if evaluation.follow_up_question and allow_follow_up:
            session.followup_used_for.append(question.id)
            session.pending_question = PendingQuestion(
                question_id=question.id,
                topic=question.topic,
                difficulty=question.difficulty,
                prompt=evaluation.follow_up_question,
                is_follow_up=True,
                parent_question_id=question.id,
                supports_code=question.supports_code,
                hints_revealed=[],
                total_hints=0,
                code_language=question.code_language,
                entry_point=question.entry_point,
                starter_code=question.starter_code,
                test_case_count=len(question.test_cases),
            )
        elif session.core_questions_answered >= session.target_questions:
            self._finalize_session(session)
        else:
            next_q = self._select_next_question(session)
            if next_q is None:
                self._finalize_session(session)
            else:
                session.asked_question_ids.append(next_q.id)
                session.pending_question = self._to_pending(next_q)

        self.storage.save(session)
        return session, turn

    def end_session_early(self, session_id: str) -> InterviewSession:
        session = self.storage.load(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")
        if session.status != "completed":
            self._finalize_session(session)
            self.storage.save(session)
        return session

    def export_markdown(self, session: InterviewSession) -> str:
        summary = session.summary or self._build_summary(session)
        role_label = ROLES.get(session.role, {}).get("label", session.role)
        lines = [
            f"# AI Technical Interview Report — {session.candidate_name}",
            "",
            f"- **Session ID:** `{session.session_id}`",
            f"- **Role:** {role_label}",
            f"- **Level:** {session.level.title()}",
            f"- **Evaluator:** `{session.evaluator_mode}`",
            f"- **Overall Score:** **{summary['overall_score']:.2f} / 10**",
            f"- **Recommendation:** **{summary['recommendation']}**",
            f"- **Duration:** {summary['total_time_seconds']}s across {summary['total_turns']} response(s)",
            "",
            "## Rubric Breakdown",
            "",
            "| Dimension | Score |",
            "|---|---:|",
            f"| Technical Accuracy | {summary['dimension_averages']['accuracy']:.2f} / 10 |",
            f"| Depth & Trade-offs | {summary['dimension_averages']['depth']:.2f} / 10 |",
            f"| Problem Solving | {summary['dimension_averages']['problem_solving']:.2f} / 10 |",
            f"| Clarity & Communication | {summary['dimension_averages']['clarity']:.2f} / 10 |",
            "",
            "## Strengths",
            "",
        ]
        for item in summary["strengths"]:
            lines.append(f"- {item}")
        lines.extend(["", "## Areas to Improve", ""])
        for item in summary["improvements"]:
            lines.append(f"- {item}")

        lines.extend(["", "## Question-by-Question Review", ""])
        for turn in session.turns:
            tag = "Follow-up" if turn.is_follow_up else "Core"
            ev = turn.evaluation
            lines.extend(
                [
                    f"### Turn {turn.turn_index} — {turn.topic} ({turn.difficulty.title()} · {tag})",
                    f"**Question:** {turn.question_text}",
                    "",
                    f"**Answer:** {'*(Skipped)*' if turn.skipped else (turn.answer_text or '*(Code only)*')}",
                    "",
                ]
            )
            if turn.code_text.strip():
                lines.extend(["```", turn.code_text, "```", ""])
            lines.extend(
                [
                    (
                        f"**Score:** {ev.scores.overall:.2f}/10 "
                        f"(Accuracy {ev.scores.accuracy:.1f} · Depth {ev.scores.depth:.1f} · "
                        f"Problem Solving {ev.scores.problem_solving:.1f} · Clarity {ev.scores.clarity:.1f})"
                    ),
                    f"**Feedback:** {ev.feedback}",
                    f"**Matched concepts:** {', '.join(ev.matched_concepts) or 'None'}",
                    f"**Missing concepts:** {', '.join(ev.missing_concepts) or 'None'}",
                    f"**Reference outline:** {ev.ideal_outline}",
                    "",
                ]
            )
        return "\n".join(lines)

    def _require_active_session(self, session_id: str) -> InterviewSession:
        session = self.storage.load(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")
        if session.status != "active":
            raise ValueError("This interview session is already completed.")
        return session

    @staticmethod
    def _build_question_plan(
        role_pool: list[Question],
        target_questions: int,
    ) -> tuple[list[str], int, int]:
        """Build a randomized mix favoring theory (e.g., 4-5 theory + 1-2 coding for 6 Qs)."""
        theory_pool = [q for q in role_pool if not q.supports_code]
        coding_pool = [q for q in role_pool if q.supports_code]

        if not coding_pool or target_questions <= 1:
            chosen_coding: list[Question] = []
        else:
            if target_questions <= 4:
                desired_coding = 1
            else:
                desired_coding = random.choice([1, 2])
            coding_n = min(desired_coding, len(coding_pool))
            chosen_coding = random.sample(coding_pool, coding_n)

        theory_needed = target_questions - len(chosen_coding)
        theory_n = min(theory_needed, len(theory_pool))
        chosen_theory = random.sample(theory_pool, theory_n)

        chosen = chosen_theory + chosen_coding
        # Backfill only if the pool had fewer theory questions than needed
        if len(chosen) < target_questions:
            used_ids = {q.id for q in chosen}
            leftovers = [q for q in role_pool if q.id not in used_ids]
            random.shuffle(leftovers)
            chosen.extend(leftovers[: target_questions - len(chosen)])

        random.shuffle(chosen)
        actual_coding = sum(1 for q in chosen if q.supports_code)
        actual_theory = len(chosen) - actual_coding
        return [q.id for q in chosen], actual_theory, actual_coding

    def _select_next_question(self, session: InterviewSession) -> Question | None:
        # Follow the randomized theory/coding plan when present
        if session.question_plan:
            for qid in session.question_plan:
                if qid not in session.asked_question_ids:
                    q = get_question_by_id(qid)
                    if q is not None:
                        return q
            return None

        pool = [
            q for q in get_questions_for_role(session.role) if q.id not in session.asked_question_ids
        ]
        if not pool:
            return None
        random.shuffle(pool)
        return pool[0]

    @staticmethod
    def _adapt_difficulty(session: InterviewSession, score: float) -> None:
        idx = DIFFICULTY_ORDER.index(session.current_difficulty)
        if score >= 7.8 and idx < len(DIFFICULTY_ORDER) - 1:
            session.current_difficulty = DIFFICULTY_ORDER[idx + 1]
        elif score < 4.5 and idx > 0:
            session.current_difficulty = DIFFICULTY_ORDER[idx - 1]

    @staticmethod
    def _to_pending(question: Question) -> PendingQuestion:
        return PendingQuestion(
            question_id=question.id,
            topic=question.topic,
            difficulty=question.difficulty,
            prompt=question.prompt,
            is_follow_up=False,
            parent_question_id=None,
            supports_code=question.supports_code,
            hints_revealed=[],
            total_hints=len(question.hints),
            code_language=question.code_language,
            entry_point=question.entry_point,
            starter_code=question.starter_code,
            test_case_count=len(question.test_cases),
        )

    def _finalize_session(self, session: InterviewSession) -> None:
        session.status = "completed"
        session.pending_question = None
        session.completed_at = utc_now_iso()
        session.summary = self._build_summary(session)

    @staticmethod
    def _build_summary(session: InterviewSession) -> dict[str, Any]:
        turns = session.turns
        if not turns:
            return {
                "overall_score": 0.0,
                "recommendation": "Incomplete",
                "dimension_averages": {
                    "accuracy": 0.0,
                    "depth": 0.0,
                    "problem_solving": 0.0,
                    "clarity": 0.0,
                },
                "strengths": ["No questions answered yet."],
                "improvements": ["Complete at least one question to receive personalized coaching."],
                "total_turns": 0,
                "core_questions": 0,
                "skipped_count": 0,
                "hints_used": 0,
                "total_time_seconds": 0,
                "topic_scores": [],
            }

        n = len(turns)
        avg_acc = round(sum(t.evaluation.scores.accuracy for t in turns) / n, 2)
        avg_dep = round(sum(t.evaluation.scores.depth for t in turns) / n, 2)
        avg_ps = round(sum(t.evaluation.scores.problem_solving for t in turns) / n, 2)
        avg_cl = round(sum(t.evaluation.scores.clarity for t in turns) / n, 2)
        overall = round(sum(t.evaluation.scores.overall for t in turns) / n, 2)

        if overall >= 8.2:
            recommendation = "Strong Hire"
        elif overall >= 6.8:
            recommendation = "Hire"
        elif overall >= 5.2:
            recommendation = "Leaning Hire"
        else:
            recommendation = "No Hire (Needs Practice)"

        # Deduplicate strengths and improvements across turns
        seen_s: list[str] = []
        seen_i: list[str] = []
        for t in turns:
            for s in t.evaluation.strengths:
                if s not in seen_s and len(seen_s) < 5:
                    seen_s.append(s)
            for imp in t.evaluation.improvements:
                if imp not in seen_i and len(seen_i) < 5:
                    seen_i.append(imp)

        topic_buckets: dict[str, list[float]] = {}
        for t in turns:
            topic_buckets.setdefault(t.topic, []).append(t.evaluation.scores.overall)
        topic_scores = [
            {"topic": topic, "score": round(sum(vals) / len(vals), 2)}
            for topic, vals in topic_buckets.items()
        ]

        return {
            "overall_score": overall,
            "recommendation": recommendation,
            "dimension_averages": {
                "accuracy": avg_acc,
                "depth": avg_dep,
                "problem_solving": avg_ps,
                "clarity": avg_cl,
            },
            "strengths": seen_s or ["Completed the interview session."],
            "improvements": seen_i or ["Keep practicing harder difficulty questions."],
            "total_turns": n,
            "core_questions": session.core_questions_answered,
            "skipped_count": sum(1 for t in turns if t.skipped),
            "hints_used": sum(t.hints_used for t in turns),
            "total_time_seconds": sum(t.elapsed_seconds for t in turns),
            "topic_scores": topic_scores,
        }
