"""The eval harness itself, driven by the fake client (no API)."""

from app.llm import LLM
from app.schemas import JudgeResult
from evals import run as eval_run
from tests.fakes import classification, happy_client

JUDGE = JudgeResult(correct=5, complete=4, grounded=5, tone=4, rationale="none")


def test_run_case_and_report(settings, tmp_path, monkeypatch):
    resolve_case = {
        "id": "E08",
        "account": "Helvetia Payments",
        "channel": "chat",
        "split": "tune",
        "messages": ["We keep getting 429s on the Screen API. What's our limit?"],
        "expected_outcome": "resolve",
        "expected_intent": "how_to",
        "expected_product": "Screen",
        "must_cite": ["KB-008"],
        "must_mention": ["Retry-After"],
        "notes": "",
    }
    row = eval_run.run_case(resolve_case, LLM(settings, happy_client(JudgeResult=JUDGE)), settings)
    assert row["outcome_ok"] and row["cited_ok"] and row["facts_ok"] and row["judge_score"] == 4.5

    eng_case = dict(
        resolve_case,
        id="E07",
        expected_outcome="escalate_eng",
        expected_intent="bug_report",
        split="holdout",
        messages=["Alerts dropped 70%. Request id req_8f21c."],
    )
    client = happy_client(Classification=classification(intent="bug_report", needs_engineering=True))
    eng_row = eval_run.run_case(eng_case, LLM(settings, client), settings)
    assert eng_row["outcome"] == "escalate_eng" and eng_row["ticket_ok"], eng_row["ticket_problems"]

    monkeypatch.setattr(eval_run, "ROOT", tmp_path)
    from datetime import UTC, datetime

    stamp, data = eval_run.write_report([row, eng_row], datetime.now(UTC), settings)
    md = (tmp_path / "reports" / f"eval_{stamp}.md").read_text(encoding="utf-8")
    assert "confusion matrix" in md and "| E08 | tune | resolve | resolve | pass" in md
    assert set(data["splits"]) == {"all", "tune", "holdout"}
