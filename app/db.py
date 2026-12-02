"""SQLite schema and small query helpers. Plain sqlite3, rows as dicts."""

import json
import sqlite3
from datetime import UTC, datetime

from app.config import ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY, name TEXT UNIQUE, tier TEXT, region TEXT, csm TEXT,
    arr_band TEXT, slack_channel TEXT, segment TEXT
);
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT, account_id TEXT, channel TEXT, status TEXT,
    queue TEXT, priority INTEGER DEFAULT 0, reason TEXT DEFAULT '', intent TEXT DEFAULT '',
    product_line TEXT DEFAULT '', urgency TEXT DEFAULT '', draft_answer TEXT DEFAULT '',
    external_ref TEXT DEFAULT '', created_at TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER, author TEXT, text TEXT,
    citations TEXT DEFAULT '[]', created_at TEXT
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER, message_id INTEGER, stage TEXT,
    input_hash TEXT, output_json TEXT, model TEXT, prompt_version TEXT, latency_ms INTEGER,
    input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0, cost_usd REAL DEFAULT 0,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS eng_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER, body TEXT, status TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS handoffs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER, bullets TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS feed (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER, kind TEXT, text TEXT, created_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def seed_accounts(conn: sqlite3.Connection) -> None:
    accounts = json.loads((ROOT / "data" / "accounts.json").read_text(encoding="utf-8"))
    for a in accounts:
        conn.execute(
            "INSERT OR REPLACE INTO accounts VALUES (:id,:name,:tier,:region,:csm,:arr_band,:slack_channel,:segment)",
            a,
        )
    conn.commit()


def one(conn: sqlite3.Connection, sql: str, *args) -> dict | None:
    row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None


def all_rows(conn: sqlite3.Connection, sql: str, *args) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def insert(conn: sqlite3.Connection, table: str, **values) -> int:
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    cur = conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", tuple(values.values()))
    conn.commit()
    return cur.lastrowid


def update_conversation(conn: sqlite3.Connection, conv_id: int, **values) -> None:
    sets = ", ".join(f"{k} = ?" for k in values)
    conn.execute(f"UPDATE conversations SET {sets} WHERE id = ?", (*values.values(), conv_id))
    conn.commit()


def account_by_name(conn: sqlite3.Connection, name: str) -> dict | None:
    return one(conn, "SELECT * FROM accounts WHERE name = ?", name)


def history(conn: sqlite3.Connection, conv_id: int) -> list[dict]:
    return all_rows(conn, "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id", conv_id)
