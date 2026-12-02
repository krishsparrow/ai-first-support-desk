"""Normalize channel payloads into (account, conversation, text). Every channel ends at pipeline.handle_message."""

import re
import sqlite3

from app.db import account_by_name, one
from app.pipeline import start_conversation

MENTION = re.compile(r"<@[A-Z0-9]+>\s*")


def web_message(conn: sqlite3.Connection, account_name: str, channel: str, conv_id: int | None) -> int:
    """Web chat and the simulated email form. Returns the conversation id to use."""
    if conv_id:
        return conv_id
    account = account_by_name(conn, account_name)
    return start_conversation(conn, account["id"], channel)


def slack_message(
    conn: sqlite3.Connection, channel_name: str, channel_id: str, thread_ts: str, default_account: str
) -> int:
    """A Slack thread is one conversation. The account comes from the shared channel's name."""
    ref = f"slack:{channel_id}:{thread_ts}"
    existing = one(conn, "SELECT id FROM conversations WHERE external_ref = ?", ref)
    if existing:
        return existing["id"]
    account = one(conn, "SELECT * FROM accounts WHERE slack_channel = ?", channel_name.lstrip("#"))
    account = account or account_by_name(conn, default_account)
    return start_conversation(conn, account["id"], "slack", external_ref=ref)


def clean_slack_text(text: str) -> str:
    return MENTION.sub("", text or "").strip()
