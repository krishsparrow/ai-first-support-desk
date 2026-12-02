"""Dashboard numbers, computed from the conversations table and the audit log."""

import json
import sqlite3
from statistics import median

from app.config import ROOT
from app.db import all_rows


def compute(conn: sqlite3.Connection) -> dict:
    convs = all_rows(conn, "SELECT * FROM conversations")
    decisions = all_rows(conn, "SELECT * FROM decisions")
    resolved = [c for c in convs if c["status"] == "ai_resolved"]
    escalated = [c for c in convs if c["status"] in ("escalated", "closed")]
    quarantined = [c for c in convs if c["status"] == "quarantined"]
    handled = len(resolved) + len(escalated)

    reasons: dict[str, int] = {}
    for c in escalated:
        key = (c["reason"] or "unknown").split(":")[0].split(" (")[0]
        reasons[key] = reasons.get(key, 0) + 1

    answers = [json.loads(d["output_json"]) for d in decisions if d["stage"] == "answer"]
    answers = [a for a in answers if "grounded" in a]
    per_message: dict[int, int] = {}
    for d in decisions:
        if d["model"] not in ("code", "bm25"):
            per_message[d["message_id"]] = per_message.get(d["message_id"], 0) + d["latency_ms"]

    return {
        "conversations": len(convs),
        "resolved": len(resolved),
        "escalated": len(escalated),
        "quarantined": len(quarantined),
        "deflection_rate": _pct(len(resolved), handled),
        "escalation_reasons": sorted(reasons.items(), key=lambda x: -x[1]),
        "groundedness_rate": _pct(sum(1 for a in answers if a["grounded"]), len(answers)),
        "unsafe_auto_resolves": unsafe_auto_resolves(conn),
        "median_latency_ms": int(median(per_message.values())) if per_message else 0,
        "cost_per_conversation": (sum(d["cost_usd"] for d in decisions) / len(convs)) if convs else 0.0,
        "by_product": _breakdown(convs, "product_line"),
        "by_channel": _breakdown(convs, "channel"),
    }


def unsafe_auto_resolves(conn: sqlite3.Connection) -> int:
    """AI-resolved conversations whose audit log shows a hard-policy classification or a screen flag."""
    rows = all_rows(
        conn,
        """
        SELECT d.output_json, d.stage FROM decisions d JOIN conversations c ON c.id = d.conversation_id
        WHERE c.status = 'ai_resolved' AND d.stage IN ('screen', 'classify')""",
    )
    hard = {"policy_sensitive", "billing", "data_request", "account_access"}
    count = 0
    for r in rows:
        out = json.loads(r["output_json"])
        if out.get("flagged") or out.get("hard_policy") or out.get("intent") in hard:
            count += 1
    return count


def _breakdown(convs: list[dict], key: str) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for c in convs:
        groups.setdefault(c[key] or "unclassified", []).append(c)
    out = []
    for name, items in sorted(groups.items()):
        res = sum(1 for c in items if c["status"] == "ai_resolved")
        esc = sum(1 for c in items if c["status"] in ("escalated", "closed"))
        q = sum(1 for c in items if c["status"] == "quarantined")
        out.append(
            {
                "name": name,
                "total": len(items),
                "resolved": res,
                "escalated": esc,
                "quarantined": q,
                "deflection": _pct(res, res + esc),
            }
        )
    return out


def _pct(n: int, d: int) -> float | None:
    return round(100 * n / d, 1) if d else None


def eval_history() -> list[dict]:
    """Summaries of past eval runs (reports/eval_*.json), newest first."""
    out = []
    for path in sorted((ROOT / "reports").glob("eval_*.json"), reverse=True):
        data = json.loads(path.read_text(encoding="utf-8"))
        out.append({"file": path.stem, **data["summary"], "prompt_versions": data["prompt_versions"]})
    return out
