"""Zero-dependency HTTP server providing a REST API and static web UI."""

from __future__ import annotations

import json
import mimetypes
import socket
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .engine import InterviewEngine
from .question_bank import ROLES, get_questions_for_role, list_roles

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_BODY_BYTES = 1_048_576  # 1 MB


def find_available_port(host: str, preferred_port: int) -> int:
    for port in range(preferred_port, preferred_port + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def create_handler(engine: InterviewEngine) -> type[BaseHTTPRequestHandler]:
    class InterviewHTTPHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep console output quiet unless overridden
            pass

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_text(
            self,
            text: str,
            content_type: str,
            status: int = HTTPStatus.OK,
            filename: str | None = None,
        ) -> None:
            raw = text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self) -> dict[str, Any]:
            length_header = self.headers.get("Content-Length", "0")
            try:
                length = int(length_header)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length header.") from exc
            if length < 0 or length > MAX_BODY_BYTES:
                raise ValueError("Request body is too large.")
            if length == 0:
                return {}
            body = self.rfile.read(length).decode("utf-8")
            parsed = json.loads(body)
            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object.")
            return parsed

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path == "/api/meta":
                roles = []
                for role in list_roles():
                    role["question_count"] = len(get_questions_for_role(role["id"]))
                    roles.append(role)
                self._send_json(
                    {
                        "roles": roles,
                        "levels": [
                            {"id": "junior", "label": "Junior (0–2 yrs)"},
                            {"id": "mid", "label": "Mid-Level (2–5 yrs)"},
                            {"id": "senior", "label": "Senior (5+ yrs)"},
                        ],
                        "evaluator_mode": engine.evaluator_mode,
                    }
                )
                return

            if path == "/api/analytics":
                query = urllib.parse.parse_qs(parsed.query)
                candidate = (query.get("candidate", [""])[0] or "").strip()
                role = (query.get("role", [""])[0] or "").strip()
                self._send_json(engine.get_analytics(candidate_filter=candidate, role_filter=role))
                return

            if path == "/api/sessions":
                self._send_json({"sessions": engine.storage.list_sessions()})
                return

            if path.startswith("/api/sessions/"):
                parts = [p for p in path.split("/") if p]
                # /api/sessions/<id>
                if len(parts) == 3:
                    session_id = parts[2]
                    try:
                        session = engine.get_session(session_id)
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                        return
                    if session is None:
                        self._send_json({"error": "Session not found."}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(session.to_dict())
                    return

                # /api/sessions/<id>/export?format=md|json
                if len(parts) == 4 and parts[3] == "export":
                    session_id = parts[2]
                    query = urllib.parse.parse_qs(parsed.query)
                    fmt = (query.get("format", ["md"])[0] or "md").lower()
                    try:
                        session = engine.get_session(session_id)
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                        return
                    if session is None:
                        self._send_json({"error": "Session not found."}, HTTPStatus.NOT_FOUND)
                        return
                    if fmt == "json":
                        self._send_text(
                            json.dumps(session.to_dict(), indent=2, ensure_ascii=False),
                            "application/json",
                            filename=f"interview-{session.session_id}.json",
                        )
                    else:
                        md = engine.export_markdown(session)
                        self._send_text(
                            md,
                            "text/markdown",
                            filename=f"interview-{session.session_id}.md",
                        )
                    return

            if path.startswith("/api/"):
                self._send_json({"error": "API route not found."}, HTTPStatus.NOT_FOUND)
                return

            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            try:
                if path == "/api/sessions":
                    body = self._read_json_body()
                    role = str(body.get("role", "software_engineer"))
                    if role not in ROLES:
                        self._send_json({"error": f"Unknown role: {role}"}, HTTPStatus.BAD_REQUEST)
                        return
                    session = engine.start_session(
                        candidate_name=str(body.get("candidate_name", "Candidate")),
                        role=role,
                        level=str(body.get("level", "mid")),
                        target_questions=int(body.get("target_questions", 5)),
                    )
                    self._send_json(session.to_dict(), HTTPStatus.CREATED)
                    return

                if path == "/api/code/run":
                    body = self._read_json_body()
                    result = engine.run_code(
                        code_text=str(body.get("code_text", "")),
                        question_id=body.get("question_id"),
                        stdin_text=str(body.get("stdin_text", "")),
                        run_tests=bool(body.get("run_tests", True)),
                    )
                    self._send_json(result)
                    return

                parts = [p for p in path.split("/") if p]
                if len(parts) == 5 and parts[0] == "api" and parts[1] == "sessions" and parts[3] == "code" and parts[4] == "run":
                    session_id = parts[2]
                    session = engine.get_session(session_id)
                    if session is None:
                        self._send_json({"error": "Session not found."}, HTTPStatus.NOT_FOUND)
                        return
                    body = self._read_json_body()
                    qid = body.get("question_id") or (session.pending_question.question_id if session.pending_question else None)
                    result = engine.run_code(
                        code_text=str(body.get("code_text", "")),
                        question_id=qid,
                        stdin_text=str(body.get("stdin_text", "")),
                        run_tests=bool(body.get("run_tests", True)),
                    )
                    self._send_json(result)
                    return

                if len(parts) == 4 and parts[0] == "api" and parts[1] == "sessions":
                    session_id, action = parts[2], parts[3]

                    if action == "answer":
                        body = self._read_json_body()
                        session, turn = engine.submit_answer(
                            session_id=session_id,
                            answer_text=str(body.get("answer_text", "")),
                            code_text=str(body.get("code_text", "")),
                            elapsed_seconds=int(body.get("elapsed_seconds", 0)),
                            skipped=bool(body.get("skipped", False)),
                            code_test_results=body.get("code_test_results"),
                            input_mode=str(body.get("input_mode", "text")),
                        )
                        self._send_json(
                            {"session": session.to_dict(), "last_turn": turn.to_dict()}
                        )
                        return

                    if action == "voice":
                        body = self._read_json_body()
                        session = engine.append_voice_event(
                            session_id=session_id,
                            speaker=str(body.get("speaker", "candidate")),
                            text=str(body.get("text", "")),
                            source=str(body.get("source", "stt")),
                        )
                        self._send_json({"session": session.to_dict()})
                        return

                    if action == "hint":
                        session, hint = engine.reveal_hint(session_id)
                        self._send_json({"session": session.to_dict(), "hint": hint})
                        return

                    if action == "finish":
                        session = engine.end_session_early(session_id)
                        self._send_json(session.to_dict())
                        return

                self._send_json({"error": "API route not found."}, HTTPStatus.NOT_FOUND)
            except KeyError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # pragma: no cover
                self._send_json({"error": f"Server error: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) == 3 and parts[0] == "api" and parts[1] == "sessions":
                session_id = parts[2]
                try:
                    deleted = engine.storage.delete(session_id)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                if not deleted:
                    self._send_json({"error": "Session not found."}, HTTPStatus.NOT_FOUND)
                    return
                self._send_json({"deleted": True, "session_id": session_id})
                return
            self._send_json({"error": "API route not found."}, HTTPStatus.NOT_FOUND)

        def _serve_static(self, req_path: str) -> None:
            rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
            base = STATIC_DIR.resolve()
            target = (base / rel).resolve()
            try:
                target.relative_to(base)
            except ValueError:
                self._send_json({"error": "Forbidden"}, HTTPStatus.FORBIDDEN)
                return

            if not target.is_file():
                target = base / "index.html"
                if not target.is_file():
                    self._send_json({"error": "Frontend assets missing."}, HTTPStatus.NOT_FOUND)
                    return

            mime_type, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return InterviewHTTPHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    engine: InterviewEngine | None = None,
) -> ThreadingHTTPServer:
    eng = engine or InterviewEngine()
    server = ThreadingHTTPServer((host, port), create_handler(eng))
    server.daemon_threads = True
    return server
