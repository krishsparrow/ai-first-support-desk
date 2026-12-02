"""One audit record per pipeline decision: what went in (hashed), what came out, which model and prompt."""

import hashlib
import json
import sqlite3

from app.db import insert, now_iso
from app.llm import LLMResult


def record(
    conn: sqlite3.Connection,
    conv_id: int,
    message_id: int,
    stage: str,
    input_text: str,
    output: dict,
    llm: LLMResult | None = None,
    model: str = "code",
    prompt_version: str = "-",
) -> None:
    insert(
        conn,
        "decisions",
        conversation_id=conv_id,
        message_id=message_id,
        stage=stage,
        input_hash=hashlib.sha256(input_text.encode("utf-8")).hexdigest()[:16],
        output_json=json.dumps(output, ensure_ascii=False),
        model=llm.model if llm else model,
        prompt_version=llm.prompt_version if llm else prompt_version,
        latency_ms=llm.latency_ms if llm else 0,
        input_tokens=llm.input_tokens if llm else 0,
        output_tokens=llm.output_tokens if llm else 0,
        cost_usd=llm.cost_usd if llm else 0.0,
        created_at=now_iso(),
    )
