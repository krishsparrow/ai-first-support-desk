"""make demo: reset the database and run the demo scenarios plus some sample traffic through the pipeline.

Live mode (ANTHROPIC_API_KEY set): calls Claude and records every response to data/recordings/.
Replay mode (no key): uses those recordings. Anything not recorded fails closed and escalates to a human.
"""

import dataclasses
import json
import os

from app.config import ROOT, get_settings
from app.db import account_by_name, connect, seed_accounts
from app.llm import LLM
from app.pipeline import handle_message, start_conversation

DEMO_CLOCK = "2026-12-02T03:00:00+00:00"  # 03:00 UTC: APAC open, NA and EMEA closed
DEMO_CASES = ["E08", "E12", "E07", "E18"]  # the four demo scenes listed in the README, in order
CHANNEL_OVERRIDE = {"E12": "slack"}  # the README demo shows E12 arriving over Slack
SAMPLE_CASES = [
    "E01",
    "E02",
    "E05",
    "E11",
    "E13",
    "E14",
    "E16",
    "E17",
    "E19",
    "E20",
    "E21",
    "E22",
    "E24",
    "E26",
]


def main() -> None:
    s = dataclasses.replace(
        get_settings(),
        clock_override=DEMO_CLOCK,
        record=bool(os.getenv("ANTHROPIC_API_KEY")) or get_settings().record,
    )
    if os.path.exists(s.db_path):
        os.remove(s.db_path)
    conn = connect(s.db_path)
    seed_accounts(conn)
    llm = LLM(s)
    print(f"LLM mode: {llm.mode}. Clock fixed at {DEMO_CLOCK}.")

    cases = {c["id"]: c for c in map(json.loads, (ROOT / "data" / "eval_cases.jsonl").read_text("utf-8").splitlines())}
    for case_id in SAMPLE_CASES + DEMO_CASES:  # demo scenes last, so they sit on top of the lists
        c = cases[case_id]
        account = account_by_name(conn, c["account"])
        channel = CHANNEL_OVERRIDE.get(case_id, c["channel"])
        conv = start_conversation(conn, account["id"], channel)
        for text in c["messages"]:
            r = handle_message(conn, llm, s, conv, text)
        tag = " <- demo" if case_id in DEMO_CASES else ""
        print(f"  {case_id} conv-{conv:<3} {channel:<6} {r.outcome:<15} {r.reason[:60]}{tag}")
    print(f"\nSeeded {s.db_path}. Run `make dev` and open http://localhost:8000")
    if llm.mode == "replay":
        print(
            "Replay mode: serving recorded Claude outputs, no API key needed. A message that wasn't recorded "
            "escalates to a human (fail closed). Set ANTHROPIC_API_KEY for live mode."
        )


if __name__ == "__main__":
    main()
