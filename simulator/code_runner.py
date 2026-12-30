"""Isolated subprocess Python code runner for the integrated coding interview IDE.

Security note: Executes code in a fresh Python subprocess with ``-I`` (isolated
mode), stripped environment variables, a temporary working directory, strict
wall-clock timeout, and capped output size. Intended for local / prototype mock
interviews (not hardened multi-tenant container isolation).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
from typing import Any

MAX_OUTPUT_CHARS = 8000
MAX_CODE_CHARS = 30_000
DEFAULT_TIMEOUT_SEC = 3.0

_HARNESS_SCRIPT = textwrap.dedent(
    """
    import inspect
    import json
    import sys
    import time
    import traceback

    payload = json.loads(sys.stdin.read())
    code = payload["code"]
    entry_point = payload.get("entry_point", "")
    test_cases = payload.get("test_cases", [])

    def _safe_repr(val, limit=240):
        try:
            s = json.dumps(val)
        except Exception:
            s = repr(val)
        return s if len(s) <= limit else s[:limit] + "..."

    def _match(actual, expected, mode):
        if mode == "unordered_pair":
            if not isinstance(actual, (list, tuple)) or len(actual) != 2:
                return False
            return sorted(actual) == sorted(expected)
        if mode == "list_from_iterable":
            try:
                return list(actual) == expected
            except TypeError:
                return False
        if mode == "float_close":
            try:
                return abs(float(actual) - float(expected)) < 1e-6
            except (TypeError, ValueError):
                return False
        if isinstance(actual, tuple) and isinstance(expected, list):
            return list(actual) == expected
        return actual == expected

    ns = {"__name__": "__candidate__"}
    compile_error = None
    t0_all = time.perf_counter()
    try:
        exec(compile(code, "<candidate_solution>", "exec"), ns)
    except Exception:
        compile_error = traceback.format_exc(limit=4)

    if compile_error:
        print(json.dumps({
            "ok": False,
            "compile_error": compile_error,
            "results": [],
            "passed": 0,
            "total": len(test_cases),
            "runtime_ms": round((time.perf_counter() - t0_all) * 1000, 2),
        }))
        sys.exit(0)

    target = ns.get(entry_point)
    if target is None:
        print(json.dumps({
            "ok": False,
            "compile_error": f"Entry point `{entry_point}` was not defined in your code.",
            "results": [],
            "passed": 0,
            "total": len(test_cases),
            "runtime_ms": round((time.perf_counter() - t0_all) * 1000, 2),
        }))
        sys.exit(0)

    results = []
    passed = 0
    for idx, tc in enumerate(test_cases, start=1):
        mode = tc.get("mode", "exact")
        name = tc.get("name", f"Test {idx}")
        expected = tc.get("expected")
        t0 = time.perf_counter()
        try:
            if mode == "class_ops":
                ops = tc.get("ops", [])
                op_args = tc.get("op_args", [])
                instance = None
                actual = []
                for op_name, args in zip(ops, op_args):
                    if op_name == entry_point:
                        instance = target(*args)
                        actual.append(None)
                    else:
                        method = getattr(instance, op_name)
                        actual.append(method(*args))
                ok = actual == expected
            elif mode == "retry_test":
                # Custom check for retry decorator questions
                attempts = {"count": 0}
                @target(max_attempts=tc["args"]["max_attempts"], exceptions=(ValueError,), base_delay=0.0, jitter=False)
                def flaky():
                    attempts["count"] += 1
                    if attempts["count"] < tc["args"]["fail_times"]:
                        raise ValueError("transient")
                    return "ok"
                if tc["args"].get("expect_raise"):
                    try:
                        flaky()
                        actual = f"returned without raising after {attempts['count']}"
                        ok = False
                    except ValueError:
                        actual = f"raised ValueError after {attempts['count']} attempts"
                        ok = attempts["count"] == expected
                else:
                    val = flaky()
                    actual = [val, attempts["count"]]
                    ok = actual == expected
            else:
                args = tc.get("args", [])
                kwargs = tc.get("kwargs", {})
                if isinstance(args, dict):
                    actual = target(**args)
                else:
                    actual = target(*args, **kwargs)
                if mode == "list_from_iterable":
                    actual = list(actual)
                elif mode == "is_generator":
                    is_gen = inspect.isgenerator(actual)
                    vals = list(actual)
                    actual = {"is_generator": is_gen, "values": vals}
                    ok = actual == expected
                else:
                    ok = _match(actual, expected, mode)
                if mode == "is_generator":
                    pass
            if mode != "retry_test" and mode != "is_generator":
                ok = _match(actual, expected, mode) if mode != "class_ops" else (actual == expected)
            runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
            if ok:
                passed += 1
            results.append({
                "name": name,
                "passed": bool(ok),
                "input": _safe_repr(tc.get("display_input", tc.get("args", tc.get("ops", "")))),
                "expected": _safe_repr(expected),
                "actual": _safe_repr(actual),
                "error": "",
                "runtime_ms": runtime_ms,
            })
        except Exception as exc:
            runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
            results.append({
                "name": name,
                "passed": False,
                "input": _safe_repr(tc.get("display_input", tc.get("args", tc.get("ops", "")))),
                "expected": _safe_repr(expected),
                "actual": "",
                "error": f"{type(exc).__name__}: {exc}",
                "runtime_ms": runtime_ms,
            })

    total_ms = round((time.perf_counter() - t0_all) * 1000, 2)
    print(json.dumps({
        "ok": passed == len(test_cases),
        "compile_error": "",
        "results": results,
        "passed": passed,
        "total": len(test_cases),
        "runtime_ms": total_ms,
    }))
    """
)


def _truncate(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} chars]"


def _safe_env() -> dict[str, str]:
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if os.name == "nt":
        for key in ("SYSTEMROOT", "WINDIR"):
            if key in os.environ:
                env[key] = os.environ[key]
    return env


def run_python_code(
    code: str,
    stdin_text: str = "",
    timeout_sec: float = DEFAULT_TIMEOUT_SEC,
) -> dict[str, Any]:
    """Execute candidate Python code as a standalone script and capture output."""
    if not code or not code.strip():
        return {
            "mode": "scratchpad",
            "ok": False,
            "stdout": "",
            "stderr": "No code provided.",
            "exit_code": -1,
            "runtime_ms": 0.0,
            "timed_out": False,
        }
    if len(code) > MAX_CODE_CHARS:
        return {
            "mode": "scratchpad",
            "ok": False,
            "stdout": "",
            "stderr": f"Code exceeds {MAX_CODE_CHARS:,} character limit.",
            "exit_code": -1,
            "runtime_ms": 0.0,
            "timed_out": False,
        }

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="interview_code_") as tmpdir:
        script_path = os.path.join(tmpdir, "solution.py")
        with open(script_path, "w", encoding="utf-8") as fh:
            fh.write(code)
        try:
            proc = subprocess.run(
                [sys.executable, "-I", script_path],
                input=stdin_text,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                cwd=tmpdir,
                env=_safe_env(),
            )
            runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "mode": "scratchpad",
                "ok": proc.returncode == 0,
                "stdout": _truncate(proc.stdout or ""),
                "stderr": _truncate(proc.stderr or ""),
                "exit_code": proc.returncode,
                "runtime_ms": runtime_ms,
                "timed_out": False,
            }
        except subprocess.TimeoutExpired as exc:
            runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
            out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            return {
                "mode": "scratchpad",
                "ok": False,
                "stdout": _truncate(out),
                "stderr": f"Execution timed out after {timeout_sec:.1f}s.",
                "exit_code": -1,
                "runtime_ms": runtime_ms,
                "timed_out": True,
            }


def run_code_with_tests(
    code: str,
    entry_point: str,
    test_cases: list[dict[str, Any]],
    timeout_sec: float = DEFAULT_TIMEOUT_SEC,
) -> dict[str, Any]:
    """Execute candidate Python code against structured unit test cases."""
    if not code or not code.strip():
        return {
            "mode": "tests",
            "ok": False,
            "compile_error": "No code provided.",
            "stdout": "",
            "stderr": "",
            "results": [],
            "passed": 0,
            "total": len(test_cases),
            "runtime_ms": 0.0,
            "timed_out": False,
        }
    if len(code) > MAX_CODE_CHARS:
        return {
            "mode": "tests",
            "ok": False,
            "compile_error": f"Code exceeds {MAX_CODE_CHARS:,} character limit.",
            "stdout": "",
            "stderr": "",
            "results": [],
            "passed": 0,
            "total": len(test_cases),
            "runtime_ms": 0.0,
            "timed_out": False,
        }

    payload = json.dumps(
        {"code": code, "entry_point": entry_point, "test_cases": test_cases}
    )
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="interview_tests_") as tmpdir:
        harness_path = os.path.join(tmpdir, "_harness.py")
        with open(harness_path, "w", encoding="utf-8") as fh:
            fh.write(_HARNESS_SCRIPT)
        try:
            proc = subprocess.run(
                [sys.executable, "-I", harness_path],
                input=payload,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                cwd=tmpdir,
                env=_safe_env(),
            )
            runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
            raw_out = (proc.stdout or "").strip()
            # Harness prints JSON as the last line; earlier lines are candidate print() output
            lines = raw_out.splitlines()
            json_line = lines[-1] if lines else ""
            user_stdout = "\n".join(lines[:-1]) if len(lines) > 1 else ""
            try:
                parsed = json.loads(json_line)
            except json.JSONDecodeError:
                return {
                    "mode": "tests",
                    "ok": False,
                    "compile_error": _truncate(proc.stderr or raw_out or "Execution failed unexpectedly."),
                    "stdout": _truncate(user_stdout),
                    "stderr": _truncate(proc.stderr or ""),
                    "results": [],
                    "passed": 0,
                    "total": len(test_cases),
                    "runtime_ms": runtime_ms,
                    "timed_out": False,
                }
            parsed["mode"] = "tests"
            parsed["stdout"] = _truncate(user_stdout)
            parsed["stderr"] = _truncate(proc.stderr or "")
            parsed["timed_out"] = False
            parsed.setdefault("runtime_ms", runtime_ms)
            return parsed
        except subprocess.TimeoutExpired:
            runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "mode": "tests",
                "ok": False,
                "compile_error": f"Execution timed out after {timeout_sec:.1f}s (check for infinite loops).",
                "stdout": "",
                "stderr": "",
                "results": [],
                "passed": 0,
                "total": len(test_cases),
                "runtime_ms": runtime_ms,
                "timed_out": True,
            }
