"""JSON persistence for interview sessions."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import InterviewSession

_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


class SessionStorage:
    """Stores and loads interview sessions as JSON files."""

    def __init__(self, base_dir: Path | str | None = None) -> None:
        if base_dir is None:
            base_dir = Path(__file__).resolve().parent.parent / "data" / "sessions"
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, session_id: str) -> Path:
        if not _SAFE_ID_RE.match(session_id):
            raise ValueError(f"Invalid session_id: {session_id!r}")
        return self.base_dir / f"{session_id}.json"

    def save(self, session: InterviewSession) -> None:
        path = self._path_for(session.session_id)
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(session.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp_path.replace(path)

    def load(self, session_id: str) -> InterviewSession | None:
        path = self._path_for(session_id)
        if not path.exists():
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
        return InterviewSession.from_dict(raw)

    def delete(self, session_id: str) -> bool:
        path = self._path_for(session_id)
        if path.exists():
            path.unlink()
            return True
        return False

    def list_sessions(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for path in self.base_dir.glob("*.json"):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            summary = raw.get("summary") or {}
            items.append(
                {
                    "session_id": raw.get("session_id", path.stem),
                    "candidate_name": raw.get("candidate_name", "Candidate"),
                    "role": raw.get("role", "software_engineer"),
                    "level": raw.get("level", "mid"),
                    "status": raw.get("status", "active"),
                    "evaluator_mode": raw.get("evaluator_mode", "offline-heuristic"),
                    "created_at": raw.get("created_at"),
                    "completed_at": raw.get("completed_at"),
                    "target_questions": raw.get("target_questions", 5),
                    "questions_answered": len(raw.get("turns", [])),
                    "overall_score": summary.get("overall_score"),
                    "recommendation": summary.get("recommendation"),
                }
            )
        items.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return items
