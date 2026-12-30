"""Cross-session candidate performance analytics calculator."""

from __future__ import annotations

from typing import Any

from .models import InterviewSession
from .question_bank import DIFFICULTY_ORDER, ROLES


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def compute_analytics(
    sessions: list[InterviewSession],
    candidate_filter: str = "",
    role_filter: str = "",
) -> dict[str, Any]:
    """Aggregate KPIs, trends, rubric scores, topics, and leaderboard across sessions."""
    all_candidates = sorted({s.candidate_name for s in sessions if s.candidate_name})
    all_roles = sorted({s.role for s in sessions if s.role})

    filtered = list(sessions)
    if candidate_filter:
        cf = candidate_filter.strip().lower()
        filtered = [s for s in filtered if s.candidate_name.lower() == cf]
    if role_filter:
        filtered = [s for s in filtered if s.role == role_filter]

    # Sort chronologically for trend charts
    filtered.sort(key=lambda s: s.created_at or "")

    scored_sessions = [s for s in filtered if s.turns]
    completed_sessions = [s for s in filtered if s.status == "completed"]
    all_turns = [t for s in filtered for t in s.turns]

    session_scores: list[float] = []
    rec_counts: dict[str, int] = {
        "Strong Hire": 0,
        "Hire": 0,
        "Leaning Hire": 0,
        "No Hire (Needs Practice)": 0,
        "Incomplete": 0,
    }
    score_trend: list[dict[str, Any]] = []

    for s in filtered:
        summary = s.summary or {}
        if s.turns:
            ov = (
                float(summary["overall_score"])
                if summary.get("overall_score") is not None
                else _avg([t.evaluation.scores.overall for t in s.turns])
            )
            session_scores.append(ov)
        else:
            ov = 0.0
        rec = summary.get("recommendation") or ("Incomplete" if s.status != "completed" or not s.turns else "No Hire (Needs Practice)")
        rec_counts[rec] = rec_counts.get(rec, 0) + 1
        if s.turns:
            score_trend.append(
                {
                    "session_id": s.session_id,
                    "candidate_name": s.candidate_name,
                    "role": s.role,
                    "role_label": ROLES.get(s.role, {}).get("label", s.role),
                    "level": s.level,
                    "date": (s.created_at or "")[:10],
                    "overall_score": round(ov, 2),
                    "recommendation": rec,
                    "turn_count": len(s.turns),
                    "status": s.status,
                }
            )

    # Dimension averages
    dim_averages = {
        "accuracy": _avg([t.evaluation.scores.accuracy for t in all_turns]),
        "depth": _avg([t.evaluation.scores.depth for t in all_turns]),
        "problem_solving": _avg([t.evaluation.scores.problem_solving for t in all_turns]),
        "clarity": _avg([t.evaluation.scores.clarity for t in all_turns]),
    }

    # Role breakdown
    role_buckets: dict[str, list[float]] = {}
    role_session_counts: dict[str, int] = {}
    for s in scored_sessions:
        ov = _avg([t.evaluation.scores.overall for t in s.turns])
        role_buckets.setdefault(s.role, []).append(ov)
        role_session_counts[s.role] = role_session_counts.get(s.role, 0) + 1
    role_breakdown = sorted(
        [
            {
                "role": r,
                "label": ROLES.get(r, {}).get("label", r),
                "sessions": role_session_counts[r],
                "avg_score": _avg(vals),
                "best_score": round(max(vals), 2),
            }
            for r, vals in role_buckets.items()
        ],
        key=lambda x: x["avg_score"],
        reverse=True,
    )

    # Difficulty breakdown
    diff_buckets: dict[str, list[float]] = {d: [] for d in DIFFICULTY_ORDER}
    for t in all_turns:
        if t.difficulty in diff_buckets:
            diff_buckets[t.difficulty].append(t.evaluation.scores.overall)
    difficulty_breakdown = [
        {
            "difficulty": d,
            "turns": len(diff_buckets[d]),
            "avg_score": _avg(diff_buckets[d]),
        }
        for d in DIFFICULTY_ORDER
    ]

    # Topic breakdown
    topic_buckets: dict[str, list[float]] = {}
    for t in all_turns:
        topic_buckets.setdefault(t.topic, []).append(t.evaluation.scores.overall)
    topic_breakdown = sorted(
        [
            {"topic": topic, "turns": len(vals), "avg_score": _avg(vals)}
            for topic, vals in topic_buckets.items()
        ],
        key=lambda x: x["avg_score"],
        reverse=True,
    )

    strengths_topics = topic_breakdown[:3]
    weak_topics = sorted(topic_breakdown, key=lambda x: x["avg_score"])[:3]

    # Hint impact
    no_hint_scores = [t.evaluation.scores.overall for t in all_turns if t.hints_used == 0 and not t.skipped]
    with_hint_scores = [t.evaluation.scores.overall for t in all_turns if t.hints_used > 0 and not t.skipped]
    hint_impact = {
        "without_hints_avg": _avg(no_hint_scores),
        "with_hints_avg": _avg(with_hint_scores),
        "turns_without_hints": len(no_hint_scores),
        "turns_with_hints": len(with_hint_scores),
    }

    # Coding test pass rate
    coding_passed = 0
    coding_total = 0
    for t in all_turns:
        tr = getattr(t, "code_test_results", None)
        if isinstance(tr, dict) and tr.get("total", 0) > 0:
            coding_passed += int(tr.get("passed", 0))
            coding_total += int(tr.get("total", 0))
    coding_pass_rate = round((coding_passed / coding_total) * 100, 1) if coding_total else None

    # Voice usage
    voice_turns_count = sum(1 for t in all_turns if getattr(t, "input_mode", "text") in ("voice", "mixed"))
    voice_events_count = sum(len(getattr(s, "voice_log", []) or []) for s in filtered)

    # Candidate leaderboard
    cand_map: dict[str, dict[str, Any]] = {}
    for s in filtered:
        key = s.candidate_name
        entry = cand_map.setdefault(
            key,
            {
                "candidate_name": key,
                "sessions": 0,
                "completed": 0,
                "scores": [],
                "latest_score": None,
                "latest_date": "",
                "recommendation": "Incomplete",
                "total_time_seconds": 0,
                "code_passed": 0,
                "code_total": 0,
            },
        )
        entry["sessions"] += 1
        if s.status == "completed":
            entry["completed"] += 1
        entry["total_time_seconds"] += sum(t.elapsed_seconds for t in s.turns)
        for t in s.turns:
            tr = getattr(t, "code_test_results", None)
            if isinstance(tr, dict) and tr.get("total", 0) > 0:
                entry["code_passed"] += int(tr.get("passed", 0))
                entry["code_total"] += int(tr.get("total", 0))
        if s.turns:
            ov = _avg([t.evaluation.scores.overall for t in s.turns])
            entry["scores"].append(ov)
            entry["latest_score"] = ov
            entry["latest_date"] = (s.created_at or "")[:10]
            entry["recommendation"] = (s.summary or {}).get("recommendation") or entry["recommendation"]

    candidate_leaderboard = sorted(
        [
            {
                "candidate_name": e["candidate_name"],
                "sessions": e["sessions"],
                "completed": e["completed"],
                "avg_score": _avg(e["scores"]),
                "best_score": round(max(e["scores"]), 2) if e["scores"] else 0.0,
                "latest_score": e["latest_score"],
                "latest_date": e["latest_date"],
                "recommendation": e["recommendation"],
                "total_time_seconds": e["total_time_seconds"],
                "test_pass_rate_pct": (
                    round((e["code_passed"] / e["code_total"]) * 100, 1) if e["code_total"] else None
                ),
            }
            for e in cand_map.values()
        ],
        key=lambda x: (x["avg_score"], x["best_score"]),
        reverse=True,
    )

    total_sessions = len(filtered)
    total_turns = len(all_turns)
    avg_resp_sec = _avg([float(t.elapsed_seconds) for t in all_turns if not t.skipped])
    skipped_turns = sum(1 for t in all_turns if t.skipped)
    hinted_turns = sum(1 for t in all_turns if t.hints_used > 0)

    return {
        "filters": {
            "candidates": all_candidates,
            "roles": [{"id": r, "label": ROLES.get(r, {}).get("label", r)} for r in all_roles],
            "active_candidate": candidate_filter,
            "active_role": role_filter,
        },
        "kpis": {
            "total_sessions": total_sessions,
            "completed_sessions": len(completed_sessions),
            "active_sessions": total_sessions - len(completed_sessions),
            "total_turns": total_turns,
            "avg_score": _avg(session_scores),
            "best_score": round(max(session_scores), 2) if session_scores else 0.0,
            "avg_response_seconds": round(avg_resp_sec, 1),
            "completion_rate_pct": round((len(completed_sessions) / total_sessions) * 100, 1) if total_sessions else 0.0,
            "hint_usage_rate_pct": round((hinted_turns / total_turns) * 100, 1) if total_turns else 0.0,
            "skip_rate_pct": round((skipped_turns / total_turns) * 100, 1) if total_turns else 0.0,
            "coding_test_pass_rate_pct": coding_pass_rate,
            "voice_turns_count": voice_turns_count,
            "voice_events_count": voice_events_count,
        },
        "score_trend": score_trend,
        "dimension_averages": dim_averages,
        "role_breakdown": role_breakdown,
        "difficulty_breakdown": difficulty_breakdown,
        "topic_breakdown": topic_breakdown,
        "strengths_topics": strengths_topics,
        "weak_topics": weak_topics,
        "hint_impact": hint_impact,
        "recommendation_distribution": rec_counts,
        "candidate_leaderboard": candidate_leaderboard,
    }
