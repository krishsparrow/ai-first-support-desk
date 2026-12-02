.PHONY: dev test lint eval demo

dev:   ## run the app on :8000
	uv run python tasks.py dev

test:  ## unit tests (Claude client mocked)
	uv run python tasks.py test

lint:
	uv run python tasks.py lint

eval:  ## eval set against the real API; writes reports/
	uv run python tasks.py eval

demo:  ## reset DB, seed accounts and the demo scenarios
	uv run python tasks.py demo
