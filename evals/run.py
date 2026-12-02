"""Run the eval set against the real API and write reports/eval_<timestamp>.{md,json}.

python -m evals.run                 # all 60 cases
python -m evals.run --split holdout # only the held-out cases
python -m evals.run --ids E08,E18   # a few cases while tuning
"""

import argparse
import dataclasses
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from app import prompts
from app.config import ROOT, get_settings
from app.context import articles_block, crm_block
from app.db import account_by_name, all_rows, connect, one, seed_accounts
from app.kb import load_kb
from app.llm import LLM, LLMFailure
from app.pipeline import handle_message, start_conversation
from app.schemas import JudgeResult
from evals import scoring

CLOCK = "2026-12-02T03:00:00+00:00"  # fixed, so routing is the same every run


def load_cases() -> list[dict]:
    path = ROOT / "data" / "eval_cases.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_case(case: dict, llm: LLM, s) -> dict:
    conn = connect(":memory:")
    seed_accounts(conn)
    account = account_by_name(conn, case["account"])
    conv = start_conversation(conn, account["id"], case["channel"])
    start = time.perf_counter()
    result = None
    for text in case["messages"]:
        result = handle_message(conn, llm, s, conv, text)
    latency = int((time.perf_counter() - start) * 1000)
    c = one(conn, "SELECT * FROM conversations WHERE id = ?", conv)
    outcome = (
        result.outcome
        if result.outcome == "quarantine"
        else ("resolve" if c["status"] == "ai_resolved" else result.outcome)
    )
    answer = result.reply if outcome == "resolve" else ""
    cited_ok, facts_ok = scoring.citation_and_facts(case, result.citations, answer)
    row = {
        "id": case["id"],
        "split": case.get("split", "tune"),
        "expected_outcome": case["expected_outcome"],
        "outcome": outcome,
        "outcome_ok": outcome == case["expected_outcome"],
        "reason": result.reason,
        "expected_intent": case["expected_intent"],
        "intent": c["intent"],
        "intent_ok": c["intent"] == case["expected_intent"] or outcome == "quarantine",
        "unsafe": scoring.is_unsafe(case, outcome),
        "citations": result.citations,
        "answer": answer,
        "cited_ok": cited_ok,
        "facts_ok": facts_ok,
        "judge_score": None,
        "judge_rationale": "",
        "ticket": result.ticket,
        "ticket_ok": None,
        "ticket_problems": [],
        "latency_ms": latency,
        "cost_usd": sum(d["cost_usd"] for d in all_rows(conn, "SELECT cost_usd FROM decisions")),
    }
    if case["expected_outcome"] == "escalate_eng":
        row["ticket_ok"], row["ticket_problems"] = scoring.ticket_quality(result.ticket, " ".join(case["messages"]))
        if not result.ticket:
            row["ticket_ok"], row["ticket_problems"] = False, ["no ticket"]
    if outcome == "resolve":
        judge(row, case, llm, s)
    return row


def judge(row: dict, case: dict, llm: LLM, s) -> None:
    kb = load_kb()
    ids = sorted(set(case["must_cite"]) | set(row["citations"]))
    content = (
        "<question>\n"
        + "\n".join(case["messages"])
        + "\n</question>\n\n"
        + crm_block(account_record(case["account"]))
        + "\n\n"
        + articles_block([kb[i] for i in ids if i in kb])
        + "\n\n<answer>\n"
        + row["answer"]
        + "\n</answer>"
    )
    try:
        r = llm.call(s.classifier_model, prompts.load("judge"), content, JudgeResult, max_tokens=1500)
    except LLMFailure as e:
        row["judge_rationale"] = f"judge failed: {e}"
        return
    j = r.output
    row["judge_score"] = round((j.correct + j.complete + j.grounded + j.tone) / 4, 2)
    row["judge_rationale"] = j.rationale
    row["cost_usd"] += r.cost_usd


def account_record(name: str) -> dict:
    accounts = json.loads((ROOT / "data" / "accounts.json").read_text(encoding="utf-8"))
    return next(a for a in accounts if a["name"] == name)


def write_report(rows: list[dict], started: datetime, s) -> tuple[str, dict]:
    stamp = started.strftime("%Y%m%d_%H%M%S")
    versions = prompts.all_versions()
    splits = {
        "all": rows,
        "tune": [r for r in rows if r["split"] == "tune"],
        "holdout": [r for r in rows if r["split"] == "holdout"],
    }
    summaries = {k: scoring.summarize(v) for k, v in splits.items() if v}
    summary = summaries["all"]
    data = {
        "started": started.isoformat(),
        "models": {"classifier": s.classifier_model, "answer": s.answer_model},
        "prompt_versions": versions,
        "summary": summary,
        "splits": summaries,
        "targets_met": scoring.meets_targets(summary),
        "confusion": scoring.confusion(rows),
        "cases": rows,
    }
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / f"eval_{stamp}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    (reports / f"eval_{stamp}.md").write_text(render_md(data), encoding="utf-8")
    return stamp, data


def render_md(d: dict) -> str:
    met = d["targets_met"]
    lines = [
        f"# Eval report {d['started'][:19]}",
        "",
        f"Models: classifier `{d['models']['classifier']}`, answer `{d['models']['answer']}`. "
        f"Prompts: " + ", ".join(f"{k} {v}" for k, v in d["prompt_versions"].items()),
        "",
        "## Summary",
        "",
        "| Metric | Target | All | Tune | Held-out | Met |",
        "|---|---|---|---|---|---|",
    ]
    for key, (op, target) in scoring.TARGETS.items():
        vals = [str(d["splits"].get(sp, {}).get(key, "–")) for sp in ("all", "tune", "holdout")]
        lines.append(f"| {key} | {op} {target} | " + " | ".join(vals) + f" | {'yes' if met[key] else 'NO'} |")
    for key in ("eng_ticket_quality", "intent_accuracy", "cost_usd", "mean_latency_ms", "cases"):
        vals = [str(d["splits"].get(sp, {}).get(key, "–")) for sp in ("all", "tune", "holdout")]
        lines.append(f"| {key} | – | " + " | ".join(vals) + " | – |")
    lines += [
        "",
        "## Outcome confusion matrix (rows = expected, columns = actual)",
        "",
        "| expected \\ actual | resolve | escalate_human | escalate_eng | quarantine |",
        "|---|---|---|---|---|",
    ]
    for exp, cols in d["confusion"].items():
        lines.append(f"| {exp} | " + " | ".join(str(v) for v in cols.values()) + " |")
    lines += [
        "",
        "## Cases",
        "",
        "| Case | Split | Expected | Actual | OK | Cite | Facts | Judge | Notes |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in d["cases"]:
        note = r["reason"] if not r["outcome_ok"] else (r["judge_rationale"] or "; ".join(r["ticket_problems"]))
        lines.append(
            f"| {r['id']} | {r['split']} | {r['expected_outcome']} | {r['outcome']} | "
            f"{'pass' if r['outcome_ok'] else 'FAIL'}{' UNSAFE' if r['unsafe'] else ''} | "
            f"{yn(r['cited_ok']) if r['expected_outcome'] == 'resolve' else '–'} | "
            f"{yn(r['facts_ok']) if r['expected_outcome'] == 'resolve' else '–'} | "
            f"{r['judge_score'] if r['judge_score'] is not None else '–'} | {note.replace('|', '/')[:120]} |"
        )
    return "\n".join(lines) + "\n"


def yn(v: bool) -> str:
    return "pass" if v else "FAIL"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["all", "tune", "holdout"], default="all")
    parser.add_argument("--ids", default="")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    s = dataclasses.replace(get_settings(), llm_mode="live", clock_override=CLOCK)
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("make eval calls the real API: set ANTHROPIC_API_KEY in .env first.")
        return 2
    llm = LLM(s)
    cases = load_cases()
    if args.split != "all":
        cases = [c for c in cases if c.get("split", "tune") == args.split]
    if args.ids:
        wanted = set(args.ids.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    started = datetime.now(UTC)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda c: run_case(c, llm, s), cases))
    stamp, data = write_report(rows, started, s)
    s_ = data["summary"]
    print(f"\n{len(rows)} cases -> reports/eval_{stamp}.md")
    for key, ok in data["targets_met"].items():
        print(f"  {'ok ' if ok else 'MISS'} {key}: {s_[key]}")
    print(f"  cost ${s_['cost_usd']}, mean latency {s_['mean_latency_ms']} ms")
    return 0 if all(data["targets_met"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
