"""One customer message in, one decision out. Web chat, Slack and evals all call handle_message().

intake -> screen (every message) -> classify -> retrieve -> [answer] -> gate -> resolve | escalate | quarantine
"""

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app import audit, gate, route, stages
from app.config import Settings
from app.db import history, insert, now_iso, one, update_conversation
from app.escalate import fallback_handoff, fallback_ticket, holding_reply, render_ticket
from app.llm import LLM, LLMFailure
from app.retrieve import retrieve
from app.schemas import Classification


@dataclass
class Result:
    conversation_id: int
    outcome: str  # resolve | escalate_human | escalate_eng | quarantine
    reason: str
    reply: str = ""  # what the customer sees; empty for quarantine
    citations: list[str] = field(default_factory=list)
    queue: str = ""
    priority: int = 0
    handoff: list[str] = field(default_factory=list)
    ticket: str = ""
    page: bool = False  # critical + Enterprise


def start_conversation(conn: sqlite3.Connection, account_id: str, channel: str, external_ref: str = "") -> int:
    return insert(
        conn,
        "conversations",
        account_id=account_id,
        channel=channel,
        status="open",
        queue="",
        external_ref=external_ref,
        created_at=now_iso(),
    )


def clock(settings: Settings) -> datetime:
    if settings.clock_override:
        return datetime.fromisoformat(settings.clock_override).astimezone(UTC)
    return datetime.now(UTC)


def handle_message(conn: sqlite3.Connection, llm: LLM, s: Settings, conv_id: int, text: str) -> Result:
    conv = one(conn, "SELECT * FROM conversations WHERE id = ?", conv_id)
    account = one(conn, "SELECT * FROM accounts WHERE id = ?", conv["account_id"])
    prior = history(conn, conv_id)
    msg_id = insert(conn, "messages", conversation_id=conv_id, author="customer", text=text, created_at=now_iso())
    thread = history(conn, conv_id)
    channel = conv["channel"]

    if conv["status"] == "quarantined":
        audit.record(conn, conv_id, msg_id, "screen", text, {"skipped": "conversation already quarantined"})
        return Result(conv_id, "quarantine", conv["reason"])

    # 1. Screen. Runs on every customer message, not only the first.
    try:
        screen_in, sr = stages.screen(llm, s, prior, text, channel)
    except LLMFailure as e:
        audit.record(conn, conv_id, msg_id, "screen", text, {"error": str(e)})
        return _escalate(conn, llm, s, conv, account, thread, msg_id, None, "screen_failed (fail closed)", [])
    audit.record(conn, conv_id, msg_id, "screen", screen_in, sr.output.model_dump(), sr)
    if sr.output.flagged:
        return _quarantine(conn, conv_id, account, sr.output.category, sr.output.reason)

    # Once a human owns the conversation, the AI only screens; it doesn't answer again.
    if conv["status"] == "escalated":
        audit.record(conn, conv_id, msg_id, "gate", text, {"outcome": "escalate_human", "reason": "already_with_human"})
        return Result(conv_id, "escalate_human", "already_with_human", queue=conv["queue"], priority=conv["priority"])

    # 2. Classify.
    try:
        cls_in, cr = stages.classify(llm, s, account, thread, channel)
    except LLMFailure as e:
        audit.record(conn, conv_id, msg_id, "classify", text, {"error": str(e)})
        return _escalate(conn, llm, s, conv, account, thread, msg_id, None, "classify_failed (fail closed)", [])
    c: Classification = cr.output
    audit.record(conn, conv_id, msg_id, "classify", cls_in, c.model_dump(), cr)
    update_conversation(conn, conv_id, intent=c.intent, product_line=c.product_line, urgency=c.urgency)

    # 3. Retrieve.
    query = " ".join(m["text"] for m in thread if m["author"] == "customer") + " " + c.summary
    articles = retrieve(query, c.product_line)
    retrieved_ids = [a.id for a in articles]
    audit.record(
        conn,
        conv_id,
        msg_id,
        "retrieve",
        query,
        {"product_line": c.product_line, "ids": retrieved_ids},
        model="bm25",
    )

    # 4. Gate part 1, then answer, then gate part 2.
    decision = gate.before_answer(c, s.confidence_threshold)
    draft, citations = "", []
    if decision is None or decision.reason.startswith("low_confidence"):
        try:
            ans_in, ar = stages.answer(llm, s, account, thread, channel, articles)
            audit.record(conn, conv_id, msg_id, "answer", ans_in, ar.output.model_dump(), ar)
            draft, citations = ar.output.answer, ar.output.citations
            decision = decision or gate.after_answer(ar.output, retrieved_ids)
        except LLMFailure as e:
            audit.record(conn, conv_id, msg_id, "answer", text, {"error": str(e)})
            decision = decision or gate.GateDecision("escalate_human", "answer_failed (fail closed)")
    audit.record(conn, conv_id, msg_id, "gate", text, {"outcome": decision.outcome, "reason": decision.reason})

    if decision.outcome == "resolve":
        insert(
            conn,
            "messages",
            conversation_id=conv_id,
            author="ai",
            text=draft,
            citations=json.dumps(citations),
            created_at=now_iso(),
        )
        update_conversation(conn, conv_id, status="ai_resolved", queue="", reason=decision.reason, draft_answer="")
        return Result(conv_id, "resolve", decision.reason, reply=draft, citations=citations)

    update_conversation(conn, conv_id, draft_answer=draft)
    return _escalate(
        conn,
        llm,
        s,
        conv,
        account,
        thread,
        msg_id,
        c,
        decision.reason,
        articles,
        eng=decision.outcome == "escalate_eng",
    )


def _quarantine(conn, conv_id: int, account: dict, category: str, reason: str) -> Result:
    update_conversation(conn, conv_id, status="quarantined", queue="quarantine", reason=f"{category}: {reason}")
    insert(
        conn,
        "feed",
        conversation_id=conv_id,
        kind="quarantine",
        text=f"QUARANTINE {account['name']} conv-{conv_id}: {category}. {reason}",
        created_at=now_iso(),
    )
    return Result(conv_id, "quarantine", f"{category}: {reason}", queue="quarantine")


def _escalate(
    conn,
    llm,
    s,
    conv,
    account,
    thread,
    msg_id,
    c: Classification | None,
    reason: str,
    articles,
    eng: bool = False,
) -> Result:
    conv_id = conv["id"]
    urgency = c.urgency if c else "normal"
    queue = route.pick_queue(account["region"], clock(s))
    prio = route.priority(account["tier"], urgency)
    page = route.should_page(account["tier"], urgency)
    audit.record(
        conn,
        conv_id,
        msg_id,
        "route",
        reason,
        {"home_region": account["region"], "queue": queue, "priority": prio, "page": page},
    )

    try:
        h_in, hr = stages.handoff(llm, s, account, thread, conv["channel"], reason)
        bullets = hr.output.bullets
        audit.record(conn, conv_id, msg_id, "handoff", h_in, hr.output.model_dump(), hr)
    except LLMFailure as e:
        bullets = fallback_handoff(account, c.summary if c else "", reason)
        audit.record(conn, conv_id, msg_id, "handoff", reason, {"error": str(e), "fallback": bullets})
    insert(conn, "handoffs", conversation_id=conv_id, bullets=json.dumps(bullets), created_at=now_iso())

    ticket = ""
    if eng and c is not None:
        try:
            t_in, tr = stages.eng_ticket(llm, s, account, thread, conv["channel"], articles)
            draft = tr.output
            audit.record(conn, conv_id, msg_id, "eng_ticket", t_in, draft.model_dump(), tr)
        except LLMFailure as e:
            draft = fallback_ticket(c)
            audit.record(conn, conv_id, msg_id, "eng_ticket", reason, {"error": str(e)})
        ticket = render_ticket(draft, account, c, conv_id)
        insert(conn, "eng_tickets", conversation_id=conv_id, body=ticket, status="open", created_at=now_iso())

    outcome = "escalate_eng" if ticket else "escalate_human"
    reply = holding_reply(outcome, queue)
    insert(conn, "messages", conversation_id=conv_id, author="ai", text=reply, created_at=now_iso())
    update_conversation(conn, conv_id, status="escalated", queue=queue, priority=prio, reason=reason)
    kind = "page" if page else outcome
    insert(
        conn,
        "feed",
        conversation_id=conv_id,
        kind=kind,
        text=f"{'PAGE ' if page else ''}{outcome} {account['name']} ({account['tier']}) -> {queue} "
        f"queue, priority {prio}: {reason}",
        created_at=now_iso(),
    )
    return Result(
        conv_id,
        outcome,
        reason,
        reply=reply,
        queue=queue,
        priority=prio,
        handoff=bullets,
        ticket=ticket,
        page=page,
    )
