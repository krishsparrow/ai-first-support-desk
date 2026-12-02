"""FastAPI app: customer chat, agent console, metrics dashboard, escalation feed.

Run with: uvicorn app.web:create_app --factory --port 8000
"""

import json
import threading

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import intake, metrics, prompts, stages
from app.config import ROOT, Settings, get_settings
from app.db import all_rows, connect, history, insert, now_iso, one, seed_accounts, update_conversation
from app.escalate import fallback_ticket, render_ticket
from app.kb import load_kb
from app.llm import LLM, LLMFailure
from app.pipeline import clock, handle_message
from app.retrieve import retrieve
from app.schemas import Classification

templates = Jinja2Templates(directory=str(ROOT / "app" / "templates"))
templates.env.filters["fromjson"] = json.loads
QUEUES = ["NA", "EMEA", "APAC", "quarantine"]


def create_app(settings: Settings | None = None, llm: LLM | None = None, conn=None) -> FastAPI:
    s = settings or get_settings()
    conn = conn or connect(s.db_path)
    seed_accounts(conn)
    llm = llm or LLM(s)
    lock = threading.Lock()  # one pipeline run at a time on the shared SQLite connection
    app = FastAPI(title="Ledgerline Support Desk")
    app.mount("/static", StaticFiles(directory=str(ROOT / "app" / "static")), name="static")
    app.state.conn, app.state.llm, app.state.settings, app.state.lock = conn, llm, s, lock

    def page(request: Request, name: str, **ctx) -> HTMLResponse:
        ctx.update(request=request, llm_mode=llm.mode, now=clock(s).strftime("%H:%M UTC"))
        return templates.TemplateResponse(request, name, ctx)

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return page(request, "home.html", m=metrics.compute(conn))

    # ---------- customer chat ----------
    @app.get("/chat", response_class=HTMLResponse)
    def chat(request: Request, conv: int | None = None):
        accounts = all_rows(conn, "SELECT * FROM accounts ORDER BY name")
        convo = one(conn, "SELECT * FROM conversations WHERE id = ?", conv) if conv else None
        msgs = history(conn, conv) if conv else []
        recent = all_rows(
            conn,
            """SELECT c.*, a.name AS account FROM conversations c JOIN accounts a
                                   ON a.id = c.account_id ORDER BY c.id DESC LIMIT 12""",
        )
        return page(request, "chat.html", accounts=accounts, convo=convo, msgs=msgs, recent=recent)

    @app.post("/chat/send", response_class=HTMLResponse)
    def chat_send(
        request: Request,
        text: str = Form(...),
        account: str = Form(""),
        channel: str = Form("chat"),
        conv: int | None = Form(None),
    ):
        with lock:
            conv_id = intake.web_message(conn, account, channel, conv)
            result = handle_message(conn, llm, s, conv_id, text.strip())
        if request.headers.get("HX-Request") and conv:
            convo = one(conn, "SELECT * FROM conversations WHERE id = ?", conv_id)
            return page(request, "_thread.html", convo=convo, msgs=history(conn, conv_id), result=result)
        return RedirectResponse(f"/chat?conv={conv_id}", status_code=303)

    # ---------- agent console ----------
    @app.get("/console", response_class=HTMLResponse)
    def console(request: Request, queue: str = "ALL"):
        rows = all_rows(
            conn,
            """SELECT c.*, a.name AS account, a.tier, a.region,
            (SELECT text FROM messages m WHERE m.conversation_id = c.id AND m.author = 'customer'
             ORDER BY m.id LIMIT 1) AS first_message
            FROM conversations c JOIN accounts a ON a.id = c.account_id
            WHERE c.status IN ('escalated', 'quarantined') ORDER BY c.priority DESC, c.created_at ASC, c.id ASC""",
        )
        counts = {q: sum(1 for r in rows if r["queue"] == q) for q in QUEUES}
        if queue != "ALL":
            rows = [r for r in rows if r["queue"] == queue]
        resolved = all_rows(
            conn,
            """SELECT c.*, a.name AS account FROM conversations c JOIN accounts a
                                     ON a.id = c.account_id WHERE c.status = 'ai_resolved' ORDER BY c.id DESC""",
        )
        return page(request, "console.html", rows=rows, counts=counts, queue=queue, queues=QUEUES, resolved=resolved)

    @app.get("/console/{conv_id}", response_class=HTMLResponse)
    def conversation(request: Request, conv_id: int):
        convo = one(conn, "SELECT * FROM conversations WHERE id = ?", conv_id)
        account = one(conn, "SELECT * FROM accounts WHERE id = ?", convo["account_id"])
        decisions = all_rows(conn, "SELECT * FROM decisions WHERE conversation_id = ? ORDER BY id", conv_id)
        handoff = one(conn, "SELECT * FROM handoffs WHERE conversation_id = ? ORDER BY id DESC", conv_id)
        ticket = one(conn, "SELECT * FROM eng_tickets WHERE conversation_id = ? ORDER BY id DESC", conv_id)
        cost = sum(d["cost_usd"] for d in decisions)
        return page(
            request,
            "conversation.html",
            convo=convo,
            account=account,
            msgs=history(conn, conv_id),
            decisions=decisions,
            handoff=handoff,
            ticket=ticket,
            cost=cost,
            kb=load_kb(),
        )

    @app.post("/console/{conv_id}/reply")
    def agent_reply(conv_id: int, text: str = Form(...), close: str = Form("")):
        insert(conn, "messages", conversation_id=conv_id, author="agent", text=text.strip(), created_at=now_iso())
        if close:
            update_conversation(conn, conv_id, status="closed", queue="")
        return RedirectResponse(f"/console/{conv_id}", status_code=303)

    @app.post("/console/{conv_id}/escalate_eng")
    def agent_escalate_eng(conv_id: int):
        with lock:
            _agent_eng_ticket(conn, llm, s, conv_id)
        return RedirectResponse(f"/console/{conv_id}", status_code=303)

    @app.post("/console/{conv_id}/release")
    def release_quarantine(conv_id: int, queue: str = Form(...)):
        update_conversation(conn, conv_id, status="escalated", queue=queue, reason="released from quarantine by agent")
        return RedirectResponse(f"/console/{conv_id}", status_code=303)

    # ---------- metrics + feed ----------
    @app.get("/metrics", response_class=HTMLResponse)
    def metrics_page(request: Request):
        return page(
            request,
            "metrics.html",
            m=metrics.compute(conn),
            evals=metrics.eval_history(),
            prompt_versions=prompts.all_versions(),
        )

    @app.get("/feed", response_class=HTMLResponse)
    def feed(request: Request):
        items = all_rows(conn, "SELECT * FROM feed ORDER BY id DESC LIMIT 100")
        return page(request, "feed.html", items=items)

    if s.slack_enabled:
        from app.slack_adapter import start_in_background

        start_in_background(conn, llm, s, lock)

    return app


def _agent_eng_ticket(conn, llm: LLM, s: Settings, conv_id: int) -> None:
    """Agent clicked 'Escalate to engineering': draft a ticket from the stored classification."""
    convo = one(conn, "SELECT * FROM conversations WHERE id = ?", conv_id)
    account = one(conn, "SELECT * FROM accounts WHERE id = ?", convo["account_id"])
    row = one(
        conn,
        "SELECT output_json FROM decisions WHERE conversation_id = ? AND stage = 'classify' ORDER BY id DESC",
        conv_id,
    )
    if not row or "intent" not in json.loads(row["output_json"]):
        return
    c = Classification.model_validate(json.loads(row["output_json"]))
    thread = history(conn, conv_id)
    articles = retrieve(" ".join(m["text"] for m in thread if m["author"] == "customer"), c.product_line)
    try:
        _, tr = stages.eng_ticket(llm, s, account, thread, convo["channel"], articles)
        draft = tr.output
    except LLMFailure:
        draft = fallback_ticket(c)
    insert(
        conn,
        "eng_tickets",
        conversation_id=conv_id,
        body=render_ticket(draft, account, c, conv_id),
        status="open",
        created_at=now_iso(),
    )
