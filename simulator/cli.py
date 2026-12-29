"""Interactive terminal mode for the AI Technical Interview Simulator."""

from __future__ import annotations

import time
from pathlib import Path

from .engine import InterviewEngine
from .question_bank import ROLES, get_questions_for_role


def _prompt_choice(label: str, options: list[tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{label}")
    for i, (_, text) in enumerate(options, start=1):
        marker = " (default)" if i - 1 == default_idx else ""
        print(f"  {i}. {text}{marker}")
    raw = input(f"Select [1-{len(options)}]: ").strip()
    if not raw:
        return options[default_idx][0]
    try:
        idx = int(raw) - 1
        if 0 <= idx < len(options):
            return options[idx][0]
    except ValueError:
        pass
    print("Invalid selection; using default.")
    return options[default_idx][0]


def _read_multiline() -> str:
    print("Type your answer. Enter a single line containing END to submit, or /hint, /skip, /quit.")
    lines: list[str] = []
    while True:
        try:
            line = input("> " if not lines else "| ")
        except EOFError:
            break
        stripped = line.strip()
        if not lines and stripped in ("/hint", "/skip", "/quit"):
            return stripped
        if stripped == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def run_cli(engine: InterviewEngine | None = None) -> None:
    eng = engine or InterviewEngine()
    print("=" * 68)
    print("  AI Technical Interview Simulator (CLI Mode)")
    print(f"  Evaluator: {eng.evaluator_mode}")
    print("=" * 68)

    name = input("\nCandidate name [Candidate]: ").strip() or "Candidate"
    role_options = [(rid, f"{meta['label']} — {meta['description']}") for rid, meta in ROLES.items()]
    role = _prompt_choice("Choose interview track:", role_options, default_idx=0)
    level = _prompt_choice(
        "Choose experience level:",
        [("junior", "Junior (0-2 yrs)"), ("mid", "Mid-Level (2-5 yrs)"), ("senior", "Senior (5+ yrs)")],
        default_idx=1,
    )
    max_q = len(get_questions_for_role(role))
    raw_count = input(f"\nNumber of core questions [1-{max_q}, default {min(3, max_q)}]: ").strip()
    try:
        target_q = int(raw_count) if raw_count else min(3, max_q)
    except ValueError:
        target_q = min(3, max_q)

    session = eng.start_session(
        candidate_name=name,
        role=role,
        level=level,
        target_questions=target_q,
    )

    while session.status == "active" and session.pending_question is not None:
        pending = session.pending_question
        tag = "FOLLOW-UP PROBE" if pending.is_follow_up else "CORE QUESTION"
        print("\n" + "-" * 68)
        print(f"[{tag}] {pending.topic} | Difficulty: {pending.difficulty.upper()}")
        print(f"Progress: {session.core_questions_answered}/{session.target_questions} core completed")
        print("-" * 68)
        print(f"\n{pending.prompt}\n")

        start_time = time.monotonic()
        while True:
            text = _read_multiline()
            if text == "/hint":
                session, hint = eng.reveal_hint(session.session_id)
                if hint:
                    print(f"\n  [HINT] {hint}\n")
                else:
                    print("\n  [HINT] No more hints available for this question.\n")
                continue
            if text == "/quit":
                session = eng.end_session_early(session.session_id)
                break
            skipped = text == "/skip"
            elapsed = int(time.monotonic() - start_time)
            session, turn = eng.submit_answer(
                session_id=session.session_id,
                answer_text="" if skipped else text,
                elapsed_seconds=elapsed,
                skipped=skipped,
            )
            ev = turn.evaluation
            print(f"\n  Score: {ev.scores.overall:.2f}/10 "
                  f"(Acc {ev.scores.accuracy:.1f} | Depth {ev.scores.depth:.1f} | "
                  f"PS {ev.scores.problem_solving:.1f} | Clarity {ev.scores.clarity:.1f})")
            print(f"  Feedback: {ev.feedback}")
            if ev.matched_concepts:
                print(f"  Matched:  {', '.join(ev.matched_concepts)}")
            if ev.missing_concepts:
                print(f"  Missing:  {', '.join(ev.missing_concepts)}")
            break

    report_md = eng.export_markdown(session)
    report_path = Path("data") / "sessions" / f"report-{session.session_id}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")

    summary = session.summary or {}
    print("\n" + "=" * 68)
    print(f"  FINAL SCORE: {summary.get('overall_score', 0.0):.2f} / 10")
    print(f"  RECOMMENDATION: {summary.get('recommendation', 'Incomplete')}")
    print(f"  Markdown report saved to: {report_path}")
    print("=" * 68)
