# CLAUDE.md — Ledgerline Support Desk

## What this is
A portfolio repo: two case studies, a 30/60/90 plan, and Ledgerline Support Desk, an AI-first support desk demo for a fictional crypto-compliance SaaS.

## Stack (do not add to this without asking)
- Python 3.12+, `uv` for deps, FastAPI, Jinja2 + HTMX, SQLite (via `sqlite3` or SQLModel)
- `anthropic` Python SDK; models set in `.env`:
  - `CLASSIFIER_MODEL=claude-haiku-5-5` (screening, classification, judging)
  - `ANSWER_MODEL=claude-sonnet-5-5` (grounded answers, escalation write-ups)
- `rank_bm25` for retrieval; `pytest`; `ruff`
- `slack_bolt` (Socket Mode; core feature, disabled cleanly if `SLACK_ENABLED=false`)

## Rules
- Every LLM call returns **structured JSON validated by a Pydantic model**. On parse failure: one retry, then fail safe to human escalation. Never fail open.
- Every pipeline decision writes an audit record (stage, input hash, output, model, prompt version, latency, cost estimate).
- Prompts live in `prompts/*.md` with a version header. Changing a prompt means bumping its version and adding a line to `docs/PROMPT_CHANGELOG.md`.
- The AI never answers questions about specific wallet attributions, risk scores of specific addresses, investigation conclusions, legal advice, or law-enforcement requests. These always go to a human (see SPEC.md "Hard policy").
- Answers must cite KB article ids. No citation → not allowed to auto-resolve.
- Unit tests mock the Claude client. Only `make eval` hits the real API.
- Keep files short and boring. Prefer one obvious function over a clever abstraction.
- No secrets in code. `.env.example` documents every variable.

## Commands
- `make dev` — run app on :8000
- `make test` — unit tests
- `make eval` — run eval set against real API, write report
- `make demo` — reset DB, seed accounts, KB, and sample conversations
- No `make` (Windows): `uv run python tasks.py dev|test|lint|eval|demo`

## Done means
Tests green, `make eval` meets the targets in `docs/EVAL_PLAN.md`, README updated.
