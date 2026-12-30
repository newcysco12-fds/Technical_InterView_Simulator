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
        self.assertIsNotNone(session.pending_question)
        self.assertEqual(session.planned_theory_count + session.planned_coding_count, 2)

        # Complete all questions (both theory and coding)
        guard = 0
        while session.status == "active":
            guard += 1
            self.assertLessEqual(guard, 6)
            pending = session.pending_question
            assert pending is not None
            if pending.supports_code and not pending.is_follow_up:
                session, _ = self.engine.submit_answer(
                    session.session_id,
                    answer_text="",
                    code_text="def solve(x):\n    return x\n",
                    elapsed_seconds=45,
                    input_mode="code",
                )
            else:
                session, _ = self.engine.submit_answer(
                    session.session_id,
                    answer_text=(
                        "Using a hash map vs balanced tree gives O(1) average lookup and O(n) space trade-off. "
                        "Edge cases include collisions, resizing, and empty inputs."
                    ),
                    elapsed_seconds=30,
                    input_mode="voice",
                )

        self.assertEqual(session.status, "completed")
        self.assertIsNotNone(session.summary)
        self.assertGreater(session.summary["overall_score"], 0.0)
        md = self.engine.export_markdown(session)
        self.assertIn("# AI Technical Interview Report — Taylor", md)
        self.assertIn("Rubric Breakdown", md)

    def test_random_mix_6_questions_theory_vs_coding(self) -> None:
        for role in ("software_engineer", "python_engineer", "backend_engineer"):
            for _ in range(10):
                session = self.engine.start_session(role=role, target_questions=6)
                self.assertEqual(len(session.question_plan), 6)
                self.assertEqual(session.planned_theory_count + session.planned_coding_count, 6)
                self.assertIn(session.planned_coding_count, (1, 2), f"Unexpected coding count for {role}: {session.planned_coding_count}")
                self.assertIn(session.planned_theory_count, (4, 5), f"Unexpected theory count for {role}: {session.planned_theory_count}")

    def test_hints_apply_small_penalty(self) -> None:
        s1 = self.engine.start_session(role="system_design", level="junior", target_questions=2)
        s2 = self.engine.start_session(role="system_design", level="junior", target_questions=2)
        # Ensure both ask the same question id for fair penalty comparison
        s2.question_plan = list(s1.question_plan)
        s2.pending_question = self.engine._to_pending(
            __import__("simulator.question_bank", fromlist=["get_question_by_id"]).get_question_by_id(s1.pending_question.question_id)
        )
        self.engine.storage.save(s2)

        s2, hint1 = self.engine.reveal_hint(s2.session_id)
        s2, hint2 = self.engine.reveal_hint(s2.session_id)
        self.assertIsNotNone(hint1)
        self.assertIsNotNone(hint2)

        answer = (
            "Use a cache layer with Redis, handle failover and retries with backoff, "
            "consider sharding, replication, and trade-offs for read-heavy scale."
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

    def test_code_runner_voice_log_and_analytics_api(self) -> None:
        # 1. Scratchpad Python execution with stdin
        status, raw, _ = self._req(
            "/api/code/run",
            method="POST",
            payload={
                "code_text": "name = input().strip()\nprint(f'hi {name}')",
                "stdin_text": "Alice\n",
                "run_tests": False,
            },
        )
        self.assertEqual(status, 200)
        res = json.loads(raw)
        self.assertTrue(res["ok"])
        self.assertIn("hi Alice", res["stdout"])

        # 2. Timeout guard
        status, raw, _ = self._req(
            "/api/code/run",
            method="POST",
            payload={"code_text": "while True:\n    pass", "run_tests": False},
        )
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(raw)["timed_out"])

        # 3. Create SWE session & verify automated test execution on swe-easy-fib
        status, raw, _ = self._req(
            "/api/sessions",
            method="POST",
            payload={
                "candidate_name": "Morgan",
                "role": "software_engineer",
                "level": "junior",
                "target_questions": 6,
            },
        )
        self.assertEqual(status, 201)
        session = json.loads(raw)
        sid = session["session_id"]
        self.assertIn(session["planned_coding_count"], (1, 2))
        self.assertIn(session["planned_theory_count"], (4, 5))
        # Confirm editor is blank if current question is coding
        self.assertEqual(session["pending_question"]["starter_code"], "")

        fib_solution = (
            "def fibonacci(n):\n"
            "    if n <= 0:\n"
            "        return []\n"
            "    out = []\n"
            "    a, b = 0, 1\n"
            "    for _ in range(n):\n"
            "        out.append(a)\n"
            "        a, b = b, a + b\n"
            "    return out\n"
        )

        status, raw, _ = self._req(
            f"/api/sessions/{sid}/code/run",
            method="POST",
            payload={"code_text": fib_solution, "question_id": "swe-easy-fib", "run_tests": True},
        )
        self.assertEqual(status, 200)
        test_res = json.loads(raw)
        self.assertTrue(test_res["ok"])
        self.assertEqual(test_res["passed"], test_res["total"])

        # 4. Log voice transcript from both interviewer & candidate
        status, _, _ = self._req(
            f"/api/sessions/{sid}/voice",
            method="POST",
            payload={"speaker": "interviewer", "text": "Walk me through your time complexity.", "source": "stt"},
        )
        self.assertEqual(status, 200)
        status, raw, _ = self._req(
            f"/api/sessions/{sid}/voice",
            method="POST",
            payload={"speaker": "candidate", "text": "I use an iterative loop for O(n) time.", "source": "stt"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(raw)["session"]["voice_log"]), 2)

        # 5. Submit voice+code answer and verify test_results + input_mode persisted
        status, raw, _ = self._req(
            f"/api/sessions/{sid}/answer",
            method="POST",
            payload={
                "answer_text": "Iterative loop gives O(n) time and O(1) extra space compared to exponential recursion.",
                "code_text": fib_solution,
                "elapsed_seconds": 40,
                "code_test_results": test_res,
                "input_mode": "voice",
            },
        )
        self.assertEqual(status, 200)
        last_turn = json.loads(raw)["last_turn"]
        self.assertEqual(last_turn["input_mode"], "voice")
        self.assertEqual(last_turn["code_test_results"]["passed"], test_res["total"])

        # 6. Analytics endpoint (unfiltered + filtered)
        status, raw, _ = self._req("/api/analytics")
        self.assertEqual(status, 200)
        analytics = json.loads(raw)
        self.assertGreaterEqual(analytics["kpis"]["total_sessions"], 1)
        self.assertEqual(analytics["kpis"]["coding_test_pass_rate_pct"], 100.0)
        self.assertEqual(analytics["kpis"]["voice_turns_count"], 1)
        self.assertEqual(analytics["kpis"]["voice_events_count"], 2)

        status, raw, _ = self._req("/api/analytics?candidate=Morgan&role=software_engineer")
        self.assertEqual(status, 200)
        filtered = json.loads(raw)
        self.assertEqual(filtered["kpis"]["total_sessions"], 1)
        self.assertEqual(filtered["candidate_leaderboard"][0]["candidate_name"], "Morgan")


class TestCodingSuites(unittest.TestCase):
    def test_editors_are_blank_and_reference_solutions_pass(self) -> None:
        from simulator.code_runner import run_code_with_tests
        from simulator.question_bank import QUESTIONS, get_question_by_id

        # Every coding question must open with a completely blank editor
        for q in QUESTIONS:
            self.assertEqual(q.starter_code, "", f"{q.id} should not pre-fill starter_code")

        reference_solutions = {
            "swe-easy-fib": (
                "def fibonacci(n):\n"
                "    out, a, b = [], 0, 1\n"
                "    for _ in range(max(0, n)):\n"
                "        out.append(a)\n"
                "        a, b = b, a + b\n"
                "    return out\n"
            ),
            "swe-easy-1": (
                "def two_sum(nums, target):\n"
                "    seen = {}\n"
                "    for i, x in enumerate(nums):\n"
                "        if target - x in seen:\n"
                "            return [seen[target - x], i]\n"
                "        seen[x] = i\n"
                "    return []\n"
            ),
            "swe-easy-2": (
                "def is_valid_brackets(s):\n"
                "    pairs = {')': '(', '}': '{', ']': '['}\n"
                "    stack = []\n"
                "    for ch in s:\n"
                "        if ch in pairs:\n"
                "            if not stack or stack.pop() != pairs[ch]:\n"
                "                return False\n"
                "        else:\n"
                "            stack.append(ch)\n"
                "    return not stack\n"
            ),
            "swe-hard-1": (
                "import heapq\n"
                "def merge_k_sorted_lists(lists):\n"
                "    heap = [(a[0], i, 0) for i, a in enumerate(lists) if a]\n"
                "    heapq.heapify(heap)\n"
                "    res = []\n"
                "    while heap:\n"
                "        v, i, j = heapq.heappop(heap)\n"
                "        res.append(v)\n"
                "        if j + 1 < len(lists[i]):\n"
                "            heapq.heappush(heap, (lists[i][j + 1], i, j + 1))\n"
                "    return res\n"
            ),
            "py-code-1": (
                "def is_palindrome(s):\n"
                "    cleaned = ''.join(ch.lower() for ch in s if ch.isalnum())\n"
                "    return cleaned == cleaned[::-1]\n"
            ),
            "be-code-1": (
                "def parse_query_params(query):\n"
                "    out = {}\n"
                "    for part in query.lstrip('?').split('&'):\n"
                "        if part and '=' in part:\n"
                "            k, v = part.split('=', 1)\n"
                "            out[k] = v\n"
                "    return out\n"
            ),
            "be-code-2": (
                "def count_recent_requests(timestamps, now, window):\n"
                "    return sum(1 for ts in timestamps if now - window <= ts <= now)\n"
            ),
            "py-hard-1": (
                "import functools\n"
                "def retry(max_attempts=3, exceptions=(Exception,), base_delay=0.0, jitter=False):\n"
                "    def dec(fn):\n"
                "        @functools.wraps(fn)\n"
                "        def wrap(*a, **kw):\n"
                "            err = None\n"
                "            for _ in range(max_attempts):\n"
                "                try:\n"
                "                    return fn(*a, **kw)\n"
                "                except exceptions as e:\n"
                "                    err = e\n"
                "            raise err\n"
                "        return wrap\n"
                "    return dec\n"
            ),
        }

        for qid, code in reference_solutions.items():
            q = get_question_by_id(qid)
            self.assertIsNotNone(q)
            assert q is not None
            self.assertTrue(q.supports_code, f"{qid} must be a coding question")
            res = run_code_with_tests(code, q.entry_point, q.test_cases)
            self.assertTrue(res["ok"], f"Reference solution failed for {qid}: {res}")


if __name__ == "__main__":
    unittest.main()
