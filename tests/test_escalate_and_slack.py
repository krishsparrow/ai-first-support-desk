from app.escalate import render_ticket
from app.pipeline import Result
from app.slack_adapter import customer_reply, escalation_card
from tests.fakes import classification, ticket

ACCOUNT = {"name": "Northwind Compliance", "tier": "Enterprise", "region": "NA"}


def test_ticket_has_spec_fields_in_order():
    body = render_ticket(ticket(), ACCOUNT, classification(product_line="Monitor", urgency="high"), 7)
    labels = [line.split(":")[0] for line in body.splitlines() if not line[0].isdigit()]
    assert labels == [
        "Title",
        "Customer",
        "Impact",
        "Urgency",
        "Repro steps",
        "Expected",
        "Actual",
        "Evidence",
        "Already ruled out",
        "Conversation",
    ]
    assert "Evidence: req_8f21c" in body
    assert "1. Open alert queue" in body


def test_slack_resolve_reply_carries_citations():
    r = Result(1, "resolve", "ok", reply="Use the batch endpoint.", citations=["KB-008"])
    assert customer_reply(r).endswith("_Sources: KB-008_")
    assert escalation_card(r, "X") is None


def test_slack_quarantine_is_silent_to_customer_and_alerts_channel():
    r = Result(2, "quarantine", "prompt_injection: ...")
    assert customer_reply(r) is None
    assert "QUARANTINE" in escalation_card(r, "Straits Exchange")["text"]


def test_slack_escalation_card_includes_handoff_and_ticket():
    r = Result(
        3,
        "escalate_eng",
        "engineering",
        reply="Thanks...",
        queue="APAC",
        priority=12,
        handoff=["a", "b", "c"],
        ticket="Title: [Monitor] x",
        page=True,
    )
    card = escalation_card(r, "Northwind Compliance", "https://slack/permalink")
    text = str(card["blocks"])
    assert "PAGE" in card["text"] and "Title: [Monitor] x" in text and "permalink" in text
