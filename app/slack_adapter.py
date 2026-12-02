"""Slack (Socket Mode) bridge. Same pipeline as web chat.

- A message in a shared customer channel (or a thread under it) is one conversation.
- Resolved: the AI replies in the thread, with KB citations.
- Escalated: a holding reply in the thread, plus a handoff card in the escalation channel.
- Quarantined: nothing to the customer; an alert in the escalation channel.

Started by the web app when SLACK_ENABLED=true. See docs/SLACK_SETUP.md.
"""

import logging
import threading

from app import intake
from app.config import Settings
from app.llm import LLM
from app.pipeline import Result, handle_message

log = logging.getLogger("slack")


def customer_reply(result: Result) -> str | None:
    """Text for the customer's thread, or None to stay silent."""
    if result.outcome == "quarantine" or result.reason == "already_with_human" or not result.reply:
        return None
    if result.citations:
        return result.reply + "\n_Sources: " + ", ".join(result.citations) + "_"
    return result.reply


def escalation_card(result: Result, account_name: str, permalink: str = "") -> dict | None:
    """Block Kit message for the escalation channel, or None when nothing should be posted."""
    if result.outcome == "resolve" or result.reason == "already_with_human":
        return None
    if result.outcome == "quarantine":
        head = f":no_entry: *QUARANTINE* {account_name} · conv-{result.conversation_id}"
        body = f"{result.reason}\nNo reply was sent to the customer. Review in the agent console."
    else:
        page = ":rotating_light: *PAGE* " if result.page else ""
        head = (
            f"{page}*{result.outcome}* {account_name} · conv-{result.conversation_id} → "
            f"*{result.queue}* queue, priority {result.priority}"
        )
        body = "\n".join(f"• {b}" for b in result.handoff)
    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": head}},
        {"type": "section", "text": {"type": "mrkdwn", "text": body}},
    ]
    if result.ticket:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": f"```{result.ticket}```"}})
    if permalink:
        blocks.append({"type": "context", "elements": [{"type": "mrkdwn", "text": f"<{permalink}|Customer thread>"}]})
    return {"text": head, "blocks": blocks}


def build_app(conn, llm: LLM, s: Settings, lock: threading.Lock):
    from slack_bolt import App  # imported here so the app runs without Slack configured

    app = App(token=s.slack_bot_token)
    channel_names: dict[str, str] = {}

    def channel_name(client, channel_id: str) -> str:
        if channel_id not in channel_names:
            info = client.conversations_info(channel=channel_id)
            channel_names[channel_id] = info["channel"]["name"]
        return channel_names[channel_id]

    @app.event("message")
    def on_message(event, client, say):
        if event.get("bot_id") or event.get("subtype"):
            return  # ignore bots (including ourselves), edits, joins
        name = channel_name(client, event["channel"])
        if name == s.slack_escalation_channel.lstrip("#"):
            return
        thread_ts = event.get("thread_ts") or event["ts"]
        text = intake.clean_slack_text(event.get("text", ""))
        if not text:
            return
        with lock:
            conv_id = intake.slack_message(conn, name, event["channel"], thread_ts, s.slack_default_account)
            result = handle_message(conn, llm, s, conv_id, text)
            account = conn.execute(
                "SELECT a.name FROM accounts a JOIN conversations c ON c.account_id = a.id WHERE c.id = ?",
                (conv_id,),
            ).fetchone()[0]
        reply = customer_reply(result)
        if reply:
            say(text=reply, thread_ts=thread_ts)
        permalink = ""
        try:
            permalink = client.chat_getPermalink(channel=event["channel"], message_ts=thread_ts)["permalink"]
        except Exception as e:  # permalink is a nice-to-have
            log.info("no permalink: %s", e)
        card = escalation_card(result, account, permalink)
        if card:
            client.chat_postMessage(channel=s.slack_escalation_channel, **card)

    @app.event("app_mention")
    def on_mention():
        pass  # mentions also arrive as "message" events; handled above

    return app


def start_in_background(conn, llm: LLM, s: Settings, lock: threading.Lock) -> None:
    if not (s.slack_bot_token and s.slack_app_token):
        log.warning("SLACK_ENABLED=true but SLACK_BOT_TOKEN / SLACK_APP_TOKEN are missing; Slack disabled.")
        return
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    handler = SocketModeHandler(build_app(conn, llm, s, lock), s.slack_app_token)
    handler.connect()  # non-blocking: runs in its own thread
    log.warning("Slack Socket Mode connected.")
