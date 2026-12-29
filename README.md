# AI Technical Interview Simulator (Python Prototype)

A zero-dependency Python prototype for running adaptive, rubric-graded technical mock interviews—complete with a modern **web UI**, **CLI mode**, **follow-up probes**, **hints**, **live code scratchpad**, **session history**, and **exportable Markdown/JSON scorecards**.

## Quick Start

Requires **Python 3.10+** (standard library only—no `pip install` needed).

### 1. Launch the Web UI

```powershell
python app.py --open
```

By default it serves on `http://127.0.0.1:8000` (and automatically picks an open port if busy).

### 2. Or Run in Terminal (CLI Mode)

```powershell
python app.py --cli
```

### 3. Run Unit Tests

```powershell
python -m unittest discover -s tests -v
```

## Optional Live LLM Evaluation

Out of the box, the simulator runs **100% offline** using a rubric-driven heuristic evaluator (`offline-heuristic`) that scores concept coverage, Big-O complexity reasoning, trade-off analysis, code signals, and clarity.

To enable live LLM grading (pure `urllib.request`, still zero extra packages), set one of the following environment variables before starting `python app.py`:

| Provider | Environment Variables | Default Model |
|---|---|---|
| **Google Gemini** | `GEMINI_API_KEY` (optional: `GEMINI_MODEL`) | `gemini-2.5-flash` |
| **OpenAI** | `OPENAI_API_KEY` (optional: `OPENAI_MODEL`) | `gpt-4o-mini` |
| **Ollama (Local)** | `OLLAMA_URL=http://127.0.0.1:11434` (optional: `OLLAMA_MODEL`) | `llama3.1` |

If an API call times out or fails, the engine automatically falls back to the offline evaluator and labels the turn accordingly.

## Tracks Included

- **Software Engineer (DSA):** Arrays/Hash Maps, Stacks, LRU Cache, Shortest Path Graphs, K-Way Merge, Rate Limiting
- **Backend Engineer:** HTTP Idempotency, SQL Indexing, Caching Patterns, Concurrency/Locking, Transactional Outbox
- **System Design:** URL Shortener, Notification Service, Real-Time Chat, Hybrid Home Feed, Consistent Hashing
- **Python Engineer:** Mutability & Data Model, Generators/Iterators, GIL/Asyncio/Multiprocessing, Retry Decorators
- **ML / AI Engineer:** Bias-Variance Trade-off, Imbalanced Metrics, Production RAG, LLM Serving & KV Cache

## Project Structure

```text
app.py                      # Entry point (web server or --cli)
simulator/
  models.py                 # Dataclasses & serialization
  question_bank.py          # Curated questions, rubric keywords, hints & follow-ups
  llm_provider.py           # Offline heuristic evaluator + Gemini/OpenAI/Ollama adapters
  engine.py                 # Adaptive difficulty, follow-up probes, scoring & reports
  storage.py                # Local JSON session persistence (data/sessions/)
  web_server.py             # Stdlib ThreadingHTTPServer + REST API
  cli.py                    # Interactive terminal simulator
static/
  index.html                # Single-page app markup
  styles.css                # Responsive dark developer UI
  app.js                    # Interactive interview room, live rubric, report & history
tests/
  test_engine.py            # Engine and live HTTP API tests
```
