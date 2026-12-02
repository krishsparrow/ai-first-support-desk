import dataclasses

import pytest

from app.config import get_settings
from app.db import connect, seed_accounts


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORD", "false")
    s = get_settings()
    return dataclasses.replace(
        s,
        db_path=":memory:",
        record=False,
        llm_mode="live",
        clock_override="2026-12-02T03:00:00+00:00",
        slack_enabled=False,
    )


@pytest.fixture
def conn():
    c = connect(":memory:")
    seed_accounts(c)
    return c
