"""Engineering ticket (SPEC section 7 format) and human handoff summary.

Claude fills the fields; Python renders the exact format, so the layout never drifts.
If Claude fails, we still escalate with a ticket full of UNKNOWNs rather than nothing.
"""

from app.schemas import Classification, EngTicketDraft, TicketField

FALLBACK_ASK = {
    "impact": "Who is affected, how many users, and what can't they do?",
    "expected": "What did you expect to happen?",
    "actual": "What happened instead, including any error message?",
    "evidence": "Can you share request ids, timestamps (with timezone) or error codes?",
    "already_ruled_out": "What have you already checked?",
}


def _field(f: TicketField, name: str) -> str:
    if f.value and f.value.strip():
        return f.value.strip()
    return f"UNKNOWN — ask customer: {f.ask_customer or FALLBACK_ASK[name]}"


def render_ticket(d: EngTicketDraft, account: dict, c: Classification, conv_id: int) -> str:
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(d.repro_steps or ["UNKNOWN — ask customer for steps"], 1))
    return "\n".join(
        [
            f"Title: [{c.product_line}] {d.symptom}",
            f"Customer: {account['name']} ({account['tier']}, {account['region']})",
            f"Impact: {_field(d.impact, 'impact')}",
            f"Urgency: {c.urgency} — {d.urgency_why}",
            "Repro steps:",
            steps,
            f"Expected: {_field(d.expected, 'expected')}",
            f"Actual: {_field(d.actual, 'actual')}",
            f"Evidence: {_field(d.evidence, 'evidence')}",
            f"Already ruled out: {_field(d.already_ruled_out, 'already_ruled_out')}",
            f"Conversation: conv-{conv_id} (/console/{conv_id})",
        ]
    )


def fallback_ticket(c: Classification) -> EngTicketDraft:
    empty = TicketField(value=None, ask_customer=None)
    return EngTicketDraft(
        symptom=c.summary,
        impact=empty,
        urgency_why="set by classifier; ticket writer failed",
        repro_steps=[],
        expected=empty,
        actual=empty,
        evidence=empty,
        already_ruled_out=empty,
    )


def fallback_handoff(account: dict, summary: str, reason: str) -> list[str]:
    return [
        f"Customer wants: {summary or 'see conversation'}",
        "Tried so far: unknown (AI handoff writer failed; read the thread)",
        f"Account: {account['name']}, {account['tier']}, {account['region']}, CSM {account['csm']}",
        "Next step: read the conversation and reply to the customer",
        f"Not auto-resolved because: {reason}",
    ]


def holding_reply(outcome: str, queue: str) -> str:
    if outcome == "escalate_eng":
        return (
            f"Thanks. I've opened an engineering escalation with the details you sent, and a specialist on our "
            f"{queue} team is now on it. They'll update you here."
        )
    return (
        f"Thanks. This needs a Ledgerline specialist, so I've passed it to our {queue} team with the full "
        f"context. You won't need to repeat anything."
    )
