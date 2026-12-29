"""Entry point for the AI Technical Interview Simulator prototype."""

from __future__ import annotations

import argparse
import os
import webbrowser

from simulator.cli import run_cli
from simulator.engine import InterviewEngine
from simulator.web_server import create_server, find_available_port


def parse_args() -> argparse.Namespace:
    env_port = os.environ.get("PORT")
    default_host = "0.0.0.0" if env_port else "127.0.0.1"
    default_port = int(env_port) if env_port else 8000

    parser = argparse.ArgumentParser(
        description="AI Technical Interview Simulator (Web UI + CLI, zero dependencies)"
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run the interactive simulator in the terminal instead of starting the web server.",
    )
    parser.add_argument(
        "--host",
        default=default_host,
        help=f"Host interface for the web server (default: {default_host}).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=default_port,
        help=f"Preferred port for the web server (default: {default_port}).",
    )
    parser.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="Automatically open the web UI in your default browser.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    engine = InterviewEngine()

    if args.cli:
        run_cli(engine)
        return

    port = args.port if os.environ.get("PORT") else find_available_port(args.host, args.port)
    server = create_server(host=args.host, port=port, engine=engine)
    url = f"http://{args.host}:{port}"

    print("=" * 64, flush=True)
    print("  AI Technical Interview Simulator", flush=True)
    print(f"  URL:       {url}", flush=True)
    print(f"  Evaluator: {engine.evaluator_mode}", flush=True)
    print("  Press Ctrl+C to stop.", flush=True)
    print("=" * 64, flush=True)

    if args.open_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
