"""Pluggable evaluation backends (offline heuristic default + optional LLM APIs).

Zero third-party dependencies: optional Gemini, OpenAI, and Ollama integrations
use Python's standard library ``urllib.request``.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

from .models import Question, RubricScores, TurnEvaluation

_TRADEOFF_TERMS = (
    "trade-off",
    "tradeoff",
    "however",
    "whereas",
    "on the other hand",
    "pros",
    "cons",
    "downside",
    "drawback",
    "alternative",
    "instead of",
    "compared to",
    "versus",
    " vs ",
    "bottleneck",
    "latency",
    "throughput",
    "scalability",
    "reliability",
    "failure",
    "timeout",
    "consistency",
)

_COMPLEXITY_RE = re.compile(
    r"o\s*\(\s*(?:1|n|k|v|e|m|log\s*n|n\s*log\s*[nk]|n\^2|n²|v\s*\+\s*e|ve|v\*e|\(v\s*\+\s*e\)\s*log\s*v)\s*\)",
    re.IGNORECASE,
)

_CODE_SIGNAL_RE = re.compile(
    r"\b(?:def|class|return|for|while|if|elif|else|try|except|async|await|select|update|where|insert|with)\b",
    re.IGNORECASE,
)


def _clamp(value: float, lo: float = 0.0, hi: float = 10.0) -> float:
    return round(max(lo, min(hi, value)), 2)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


class OfflineHeuristicEvaluator:
    """Deterministic, zero-dependency evaluator using concept & rubric heuristics."""

    mode_name = "offline-heuristic"

    def evaluate(
        self,
        question: Question,
        question_text: str,
        answer_text: str,
        code_text: str = "",
        hints_used: int = 0,
        skipped: bool = False,
        is_follow_up: bool = False,
        allow_follow_up: bool = False,
        code_test_results: dict[str, Any] | None = None,
    ) -> TurnEvaluation:
        if skipped or (not answer_text.strip() and not code_text.strip()):
            return TurnEvaluation(
                scores=RubricScores(accuracy=0.0, depth=0.0, problem_solving=0.0, clarity=0.0),
                matched_concepts=[],
                missing_concepts=list(question.key_concepts),
                feedback=(
                    "Question skipped. Review the reference outline below to strengthen this topic "
                    "before your next mock interview."
                ),
                strengths=[],
                improvements=[
                    f"Practice articulating: {', '.join(question.key_concepts[:3])}.",
                    "Even a partial structured answer (assumptions -> approach -> trade-offs) scores better than skipping.",
                ],
                ideal_outline=question.ideal_outline,
                evaluator_mode=self.mode_name,
                follow_up_question=None,
            )

        combined_raw = f"{answer_text}\n{code_text}".strip()
        combined = f" {combined_raw.lower()} "
        words = re.findall(r"[a-zA-Z0-9_']+", answer_text)
        word_count = len(words)
        has_code = bool(code_text.strip()) or "```" in answer_text
        code_lines = [ln for ln in code_text.splitlines() if ln.strip()]
        code_signals = len(_CODE_SIGNAL_RE.findall(code_text)) if code_text.strip() else 0

        # 1. Concept matching
        matched: list[str] = []
        missing: list[str] = []
        for concept in question.key_concepts:
            keywords = question.concept_keywords.get(concept, [concept.lower()])
            hit = any(self._keyword_matches(kw, combined) for kw in keywords)
            if hit:
                matched.append(concept)
            else:
                missing.append(concept)

        coverage = len(matched) / max(1, len(question.key_concepts))

        # 2. Structural & analytical signals
        tradeoff_hits = sum(1 for term in _TRADEOFF_TERMS if term in combined)
        complexity_hits = len(_COMPLEXITY_RE.findall(combined_raw))
        has_bullets = bool(re.search(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", answer_text))
        paragraphs = [p for p in re.split(r"\n\s*\n", answer_text.strip()) if p.strip()]
        edge_case_mention = any(
            term in combined for term in ("edge case", "empty", "null", "none", "duplicate", "overflow", "negative", "failure", "error")
        )

        # Pure coding-only turn (candidate wrote code in the plain coding editor, no voice answer)
        if question.supports_code and not answer_text.strip() and code_text.strip() and not is_follow_up:
            has_tests = isinstance(code_test_results, dict) and code_test_results.get("total", 0) > 0
            if has_tests:
                passed = int(code_test_results.get("passed", 0))
                total = int(code_test_results.get("total", 0))
                ratio = passed / total
                accuracy = _clamp(2.5 + 7.2 * ratio - min(1.2, hints_used * 0.4))
                problem_solving = _clamp(2.8 + 6.9 * ratio - min(0.6, hints_used * 0.2))
                depth = _clamp(4.0 + 4.0 * ratio + (1.0 if code_signals >= 4 else 0.0))
                clarity = _clamp(5.0 + 2.5 * min(1.0, len(code_lines) / 6.0) + (1.0 if "return" in code_text else 0.0))
                verdict = (
                    f"Great coding solution! All {passed}/{total} test cases passed."
                    if passed == total
                    else f"Your code passed {passed}/{total} test cases."
                )
                strengths = [f"Passed {passed}/{total} automated coding test cases."] if passed > 0 else ["Submitted executable Python code."]
                improvements = (
                    []
                    if passed == total
                    else [f"Debug the remaining {total - passed} failing test case(s) and check edge cases."]
                )
            else:
                accuracy = _clamp(4.5 + min(3.0, code_signals * 0.6) - min(1.2, hints_used * 0.4))
                problem_solving = _clamp(4.5 + min(3.0, len(code_lines) * 0.4))
                depth = _clamp(4.5 + min(2.5, code_signals * 0.5))
                clarity = _clamp(5.0 + min(2.5, len(code_lines) * 0.35))
                verdict = "Code submitted successfully."
                strengths = ["Submitted structured code implementation."]
                improvements = ["Run the automated tests to verify edge cases before submitting."]

            scores = RubricScores(
                accuracy=accuracy,
                depth=depth,
                problem_solving=problem_solving,
                clarity=clarity,
            )
            return TurnEvaluation(
                scores=scores,
                matched_concepts=list(question.key_concepts[:2]) if scores.overall >= 7.0 else [],
                missing_concepts=[] if scores.overall >= 8.0 else list(question.key_concepts[-1:]),
                feedback=verdict,
                strengths=strengths,
                improvements=improvements,
                ideal_outline=question.ideal_outline,
                evaluator_mode=self.mode_name,
                follow_up_question=None,
            )

        # Follow-up answers are naturally more focused/shorter than primary answers
        if is_follow_up:
            length_bonus = min(1.0, word_count / 35.0)
            accuracy = 3.5 + 4.5 * min(1.0, coverage + 0.25) + (1.0 if tradeoff_hits >= 1 else 0.0)
            depth = 3.0 + 3.0 * length_bonus + 2.0 * min(1.0, tradeoff_hits / 2.0) + (1.0 if complexity_hits else 0.0)
            problem_solving = 3.5 + 3.0 * coverage + 1.5 * length_bonus + (1.0 if edge_case_mention else 0.0)
            clarity = 4.0 + 2.5 * length_bonus + (1.0 if has_bullets or len(paragraphs) >= 2 else 0.0) + (0.8 if word_count >= 15 else 0.0)
        else:
            length_score = min(1.0, word_count / 90.0)
            accuracy = 1.5 + 7.5 * coverage
            if complexity_hits:
                accuracy += 0.6
            if has_code and code_signals >= 3:
                accuracy += 0.5

            depth = 1.8 + 3.2 * coverage + 2.2 * min(1.0, tradeoff_hits / 3.0) + 1.2 * length_score
            if complexity_hits:
                depth += 1.0
            if edge_case_mention:
                depth += 0.6

            problem_solving = 1.8 + 4.4 * coverage + 1.6 * length_score
            if edge_case_mention:
                problem_solving += 0.9
            if has_code and len(code_lines) >= 3 and code_signals >= 2:
                problem_solving += 1.0
            elif question.supports_code and not has_code:
                problem_solving -= 0.4

            clarity = 2.6 + 3.0 * min(1.0, word_count / 60.0)
            if has_bullets or len(paragraphs) >= 2:
                clarity += 1.5
            if word_count > 180 and not has_bullets and len(paragraphs) < 2:
                clarity -= 0.8  # Wall-of-text penalty
            if coverage >= 0.4:
                clarity += 1.2
            if has_code and word_count >= 25:
                clarity += 0.6

        # Apply automated code test suite impact when tests were executed
        test_summary_note = ""
        if isinstance(code_test_results, dict) and code_test_results.get("total", 0) > 0:
            passed = int(code_test_results.get("passed", 0))
            total = int(code_test_results.get("total", 0))
            pass_ratio = passed / total
            if pass_ratio == 1.0:
                accuracy += 0.9
                problem_solving += 1.1
                test_summary_note = f" All {passed}/{total} coding tests passed."
            elif pass_ratio >= 0.5:
                accuracy += 0.2
                problem_solving += 0.3
                test_summary_note = f" Passed {passed}/{total} coding tests."
            else:
                accuracy -= 0.6
                problem_solving -= 0.6
                test_summary_note = f" Only {passed}/{total} coding tests passed."

        # Apply transparent penalty for hints used
        hint_penalty = min(1.2, hints_used * 0.4)
        accuracy = _clamp(accuracy - hint_penalty)
        problem_solving = _clamp(problem_solving - hint_penalty * 0.5)
        depth = _clamp(depth)
        clarity = _clamp(clarity)

        scores = RubricScores(
            accuracy=accuracy,
            depth=depth,
            problem_solving=problem_solving,
            clarity=clarity,
        )

        # 3. Strengths & improvements
        strengths: list[str] = []
        if isinstance(code_test_results, dict) and code_test_results.get("total", 0) > 0:
            p, tot = int(code_test_results.get("passed", 0)), int(code_test_results.get("total", 0))
            if p == tot:
                strengths.append(f"Passed all {p}/{tot} automated coding test cases.")
        if matched:
            strengths.append(f"Covered core concepts: {', '.join(matched[:4])}.")
        if complexity_hits:
            strengths.append("Included explicit Big-O complexity reasoning.")
        if tradeoff_hits >= 2:
            strengths.append("Discussed trade-offs, alternatives, or system constraints.")
        if edge_case_mention:
            strengths.append("Proactively considered edge cases or failure modes.")
        if has_code and code_signals >= 2:
            strengths.append("Provided concrete code/query implementation details.")
        if has_bullets or len(paragraphs) >= 2:
            strengths.append("Well-structured explanation that is easy to follow.")
        if not strengths:
            strengths.append("Attempted the question directly—keep building out technical depth.")

        improvements: list[str] = []
        if isinstance(code_test_results, dict) and code_test_results.get("total", 0) > 0:
            p, tot = int(code_test_results.get("passed", 0)), int(code_test_results.get("total", 0))
            if p < tot:
                improvements.append(
                    f"Fix failing coding tests ({p}/{tot} passed) — check edge cases and return values."
                )
        if missing:
            improvements.append(f"Address missing concepts: {', '.join(missing[:3])}.")
        if not complexity_hits and question.expected_complexity:
            improvements.append(
                f"State time and space complexity explicitly (expected: {question.expected_complexity})."
            )
        if tradeoff_hits == 0:
            improvements.append("Compare at least one alternative approach and explain the trade-off.")
        if not edge_case_mention:
            improvements.append("Call out edge cases, empty/invalid inputs, or failure handling.")
        if word_count < 35 and not is_follow_up:
            improvements.append("Expand your answer slightly—aim for 3–5 concise sentences plus concrete details.")
        if hints_used > 0:
            improvements.append(f"Used {hints_used} hint(s), resulting in a small -{hint_penalty:.1f} penalty.")

        # 4. Feedback summary
        overall = scores.overall
        if overall >= 8.2:
            verdict = "Strong answer."
        elif overall >= 6.5:
            verdict = "Solid answer with a few opportunities to go deeper."
        elif overall >= 4.5:
            verdict = "Good starting point, though key technical details were missed."
        else:
            verdict = "Early-stage answer—focus on the fundamentals and structure below."

        coverage_pct = int(round(coverage * 100))
        feedback = (
            f"{verdict} You hit {len(matched)}/{len(question.key_concepts)} rubric concepts "
            f"({coverage_pct}% coverage).{test_summary_note}"
        )
        if missing:
            feedback += f" Adding {missing[0].lower()} would meaningfully strengthen this response."

        # 5. Optional follow-up question
        follow_up: str | None = None
        if allow_follow_up and not is_follow_up:
            if missing and overall < 8.0:
                follow_up = (
                    f"Good start—let's dig into one gap: how does **{missing[0]}** "
                    f"factor into your solution for {question.topic}?"
                )
            elif question.follow_ups:
                follow_up = question.follow_ups[0]

        return TurnEvaluation(
            scores=scores,
            matched_concepts=matched,
            missing_concepts=missing,
            feedback=feedback,
            strengths=strengths,
            improvements=improvements,
            ideal_outline=question.ideal_outline,
            evaluator_mode=self.mode_name,
            follow_up_question=follow_up,
        )

    @staticmethod
    def _keyword_matches(keyword: str, normalized_text: str) -> bool:
        kw = keyword.lower()
        if len(kw) <= 3 and kw.strip().isalpha():
            return bool(re.search(rf"\b{re.escape(kw.strip())}\b", normalized_text))
        return kw in normalized_text


class BaseLLMProvider:
    """Base class for optional REST LLM evaluators with graceful offline fallback."""

    mode_name = "llm"

    def __init__(self, fallback: OfflineHeuristicEvaluator | None = None) -> None:
        self.fallback = fallback or OfflineHeuristicEvaluator()

    def _build_prompt(
        self,
        question: Question,
        question_text: str,
        answer_text: str,
        code_text: str,
        hints_used: int,
        is_follow_up: bool,
        allow_follow_up: bool,
    ) -> str:
        follow_up_instruction = (
            'Include a concise, insightful "follow_up_question" string (or null if none needed).'
            if allow_follow_up and not is_follow_up
            else 'Set "follow_up_question" to null.'
        )
        return (
            "You are a senior technical interviewer evaluating a candidate's response.\n"
            f"Topic: {question.topic} ({question.difficulty})\n"
            f"Question asked: {question_text}\n"
            f"Expected key concepts: {question.key_concepts}\n"
            f"Reference outline: {question.ideal_outline}\n"
            f"Hints used by candidate: {hints_used}\n"
            f"Candidate answer:\n{answer_text}\n"
            + (f"\nCandidate code/snippet:\n{code_text}\n" if code_text.strip() else "")
            + "\nReturn ONLY valid JSON with this exact schema:\n"
            "{\n"
            '  "scores": {"accuracy": 0-10, "depth": 0-10, "problem_solving": 0-10, "clarity": 0-10},\n'
            '  "matched_concepts": ["..."],\n'
            '  "missing_concepts": ["..."],\n'
            '  "feedback": "2-3 concise sentences",\n'
            '  "strengths": ["..."],\n'
            '  "improvements": ["..."],\n'
            '  "follow_up_question": null or "..."\n'
            "}\n"
            + follow_up_instruction
        )

    def _call_api(self, prompt: str) -> str:
        raise NotImplementedError

    def evaluate(
        self,
        question: Question,
        question_text: str,
        answer_text: str,
        code_text: str = "",
        hints_used: int = 0,
        skipped: bool = False,
        is_follow_up: bool = False,
        allow_follow_up: bool = False,
        code_test_results: dict[str, Any] | None = None,
    ) -> TurnEvaluation:
        if skipped or (not answer_text.strip() and not code_text.strip()):
            return self.fallback.evaluate(
                question,
                question_text,
                answer_text,
                code_text=code_text,
                hints_used=hints_used,
                skipped=skipped,
                is_follow_up=is_follow_up,
                allow_follow_up=False,
                code_test_results=code_test_results,
            )
        prompt = self._build_prompt(
            question, question_text, answer_text, code_text, hints_used, is_follow_up, allow_follow_up
        )
        try:
            raw_text = self._call_api(prompt)
            data = _extract_json_object(raw_text)
            if not data:
                raise ValueError("LLM response did not contain valid JSON.")
            raw_scores = data.get("scores", {})
            hint_penalty = min(1.2, hints_used * 0.4)
            scores = RubricScores(
                accuracy=_clamp(float(raw_scores.get("accuracy", 5.0)) - hint_penalty),
                depth=_clamp(float(raw_scores.get("depth", 5.0))),
                problem_solving=_clamp(float(raw_scores.get("problem_solving", 5.0)) - hint_penalty * 0.5),
                clarity=_clamp(float(raw_scores.get("clarity", 5.0))),
            )
            follow_up = data.get("follow_up_question")
            if not (allow_follow_up and not is_follow_up) or not follow_up:
                follow_up = None
            return TurnEvaluation(
                scores=scores,
                matched_concepts=[str(c) for c in data.get("matched_concepts", [])][:8],
                missing_concepts=[str(c) for c in data.get("missing_concepts", [])][:8],
                feedback=str(data.get("feedback", "")),
                strengths=[str(s) for s in data.get("strengths", [])][:5],
                improvements=[str(i) for i in data.get("improvements", [])][:5],
                ideal_outline=question.ideal_outline,
                evaluator_mode=self.mode_name,
                follow_up_question=str(follow_up) if follow_up else None,
            )
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
            ev = self.fallback.evaluate(
                question,
                question_text,
                answer_text,
                code_text=code_text,
                hints_used=hints_used,
                skipped=skipped,
                is_follow_up=is_follow_up,
                allow_follow_up=allow_follow_up,
            )
            ev.evaluator_mode = f"{self.fallback.mode_name} (fallback)"
            return ev


class GeminiEvaluator(BaseLLMProvider):
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.mode_name = f"gemini:{model}"

    def _call_api(self, prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = json.dumps(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["candidates"][0]["content"]["parts"][0]["text"]


class OpenAIEvaluator(BaseLLMProvider):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.mode_name = f"openai:{model}"

    def _call_api(self, prompt: str) -> str:
        url = "https://api.openai.com/v1/chat/completions"
        payload = json.dumps(
            {
                "model": self.model,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"]


class OllamaEvaluator(BaseLLMProvider):
    def __init__(self, base_url: str, model: str = "llama3.1") -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.mode_name = f"ollama:{model}"

    def _call_api(self, prompt: str) -> str:
        url = f"{self.base_url}/api/generate"
        payload = json.dumps(
            {"model": self.model, "prompt": prompt, "stream": False, "format": "json"}
        ).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["response"]


def create_default_evaluator() -> OfflineHeuristicEvaluator | BaseLLMProvider:
    """Select an evaluator automatically based on environment variables."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        return GeminiEvaluator(gemini_key, os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        return OpenAIEvaluator(openai_key, os.getenv("OPENAI_MODEL", "gpt-4o-mini"))

    ollama_url = os.getenv("OLLAMA_URL", "").strip()
    if ollama_url:
        return OllamaEvaluator(ollama_url, os.getenv("OLLAMA_MODEL", "llama3.1"))

    return OfflineHeuristicEvaluator()
