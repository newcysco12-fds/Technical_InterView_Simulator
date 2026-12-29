"""Unit tests for the AI Technical Interview Simulator prototype."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from simulator.engine import InterviewEngine
from simulator.llm_provider import OfflineHeuristicEvaluator
from simulator.storage import SessionStorage
from simulator.web_server import create_server


class TestInterviewEngine(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.storage = SessionStorage(Path(self._tmp.name))
        self.engine = InterviewEngine(
            storage=self.storage, evaluator=OfflineHeuristicEvaluator()
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_start_and_complete_session_with_scoring(self) -> None:
        session = self.engine.start_session(
            candidate_name="Taylor",
            role="software_engineer",
            level="junior",
            target_questions=2,
        )
        self.assertEqual(session.status, "active")
        self.assertEqual(session.current_difficulty, "easy")
        self.assertIsNotNone(session.pending_question)

        # Give a thorough answer that should trigger a strong score and difficulty bump
        strong_answer = (
            "A brute force nested loop takes O(n^2) time and O(1) space. "
            "Instead, I use a hash map (dict) in a single pass to store value -> index "
            "and check if target - num is already seen before inserting. "
            "That trade-off gives O(n) time and O(n) memory. "
            "Edge cases include duplicate numbers, negative values, empty arrays, and no solution.\n\n"
            "- Time complexity: O(n)\n- Space complexity: O(n)"
        )
        code = (
            "def two_sum(nums, target):\n"
            "    seen = {}\n"
            "    for i, x in enumerate(nums):\n"
            "        if target - x in seen:\n"
            "            return [seen[target - x], i]\n"
            "        seen[x] = i\n"
            "    return []\n"
        )
        session, turn1 = self.engine.submit_answer(
            session.session_id,
            answer_text=strong_answer,
            code_text=code,
            elapsed_seconds=45,
        )
        self.assertGreaterEqual(turn1.evaluation.scores.overall, 7.5)
        self.assertEqual(session.current_difficulty, "medium")

        # Complete remaining pending questions (including any follow-up probe)
        guard = 0
        while session.status == "active":
            guard += 1
            self.assertLessEqual(guard, 6)
            session, _ = self.engine.submit_answer(
                session.session_id,
                answer_text="Using a stack LIFO approach with a closing-to-opening map gives O(n) time and O(n) space.",
                elapsed_seconds=30,
            )

        self.assertEqual(session.status, "completed")
        self.assertIsNotNone(session.summary)
        self.assertGreater(session.summary["overall_score"], 0.0)
        md = self.engine.export_markdown(session)
        self.assertIn("# AI Technical Interview Report — Taylor", md)
        self.assertIn("Rubric Breakdown", md)

    def test_hints_apply_small_penalty(self) -> None:
        s1 = self.engine.start_session(role="backend_engineer", level="junior", target_questions=2)
        s2 = self.engine.start_session(role="backend_engineer", level="junior", target_questions=2)

        s2, hint1 = self.engine.reveal_hint(s2.session_id)
        s2, hint2 = self.engine.reveal_hint(s2.session_id)
        self.assertIsNotNone(hint1)
        self.assertIsNotNone(hint2)

        answer = (
            "GET, PUT, and DELETE are idempotent while POST is not. "
            "For payment retries over unreliable networks, require an Idempotency-Key header "
            "backed by a unique database constraint and replay the stored 200 status response."
        )
        _, t1 = self.engine.submit_answer(s1.session_id, answer_text=answer)
        _, t2 = self.engine.submit_answer(s2.session_id, answer_text=answer)
        self.assertLess(t2.evaluation.scores.accuracy, t1.evaluation.scores.accuracy)

    def test_skip_and_end_early(self) -> None:
        session = self.engine.start_session(role="system_design", level="mid", target_questions=3)
        session, turn = self.engine.submit_answer(session.session_id, skipped=True)
        self.assertTrue(turn.skipped)
        self.assertEqual(turn.evaluation.scores.overall, 0.0)
        self.assertEqual(session.current_difficulty, "easy")

        finished = self.engine.end_session_early(session.session_id)
        self.assertEqual(finished.status, "completed")
        self.assertEqual(finished.summary["skipped_count"], 1)


class TestWebServerAPI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        storage = SessionStorage(Path(self._tmp.name))
        engine = InterviewEngine(storage=storage, evaluator=OfflineHeuristicEvaluator())
        self.server = create_server(host="127.0.0.1", port=0, engine=engine)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self._tmp.cleanup()

    def _req(self, path: str, method: str = "GET", payload: dict | None = None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8"), resp.headers.get("Content-Type", "")

    def test_full_api_lifecycle(self) -> None:
        # Static UI
        status, html, ctype = self._req("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("AI Technical Interview Simulator", html)

        # Metadata
        status, raw, _ = self._req("/api/meta")
        self.assertEqual(status, 200)
        meta = json.loads(raw)
        self.assertEqual(meta["evaluator_mode"], "offline-heuristic")
        self.assertGreaterEqual(len(meta["roles"]), 5)

        # Create session
        status, raw, _ = self._req(
            "/api/sessions",
            method="POST",
            payload={
                "candidate_name": "Jordan",
                "role": "python_engineer",
                "level": "mid",
                "target_questions": 2,
            },
        )
        self.assertEqual(status, 201)
        session = json.loads(raw)
        sid = session["session_id"]

        # Hint
        status, raw, _ = self._req(f"/api/sessions/{sid}/hint", method="POST", payload={})
        self.assertEqual(status, 200)
        self.assertIsNotNone(json.loads(raw)["hint"])

        # Answer & finish
        status, raw, _ = self._req(
            f"/api/sessions/{sid}/answer",
            method="POST",
            payload={
                "answer_text": "Generators use yield and implement __iter__ and __next__ lazily with O(1) memory.",
                "elapsed_seconds": 25,
            },
        )
        self.assertEqual(status, 200)

        status, raw, _ = self._req(f"/api/sessions/{sid}/finish", method="POST", payload={})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["status"], "completed")

        # Export markdown
        status, md, ctype = self._req(f"/api/sessions/{sid}/export?format=md")
        self.assertEqual(status, 200)
        self.assertIn("text/markdown", ctype)
        self.assertIn("Jordan", md)

        # List & delete
        status, raw, _ = self._req("/api/sessions")
        self.assertEqual(len(json.loads(raw)["sessions"]), 1)

        status, raw, _ = self._req(f"/api/sessions/{sid}", method="DELETE")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(raw)["deleted"])


if __name__ == "__main__":
    unittest.main()
