import re

from fastapi.testclient import TestClient

from app.config import ROOT
from app.llm import LLM
from app.prompts import all_versions
from app.web import create_app
from tests.fakes import happy_client


def test_every_prompt_has_a_version_and_a_changelog_line():
    changelog = (ROOT / "docs" / "PROMPT_CHANGELOG.md").read_text(encoding="utf-8")
    for name, version in all_versions().items():
        assert re.fullmatch(r"\d+\.\d+\.\d+", version)
        assert f"{name} {version}" in changelog, f"add '{name} {version}' to docs/PROMPT_CHANGELOG.md"


def test_pages_render_and_chat_runs_pipeline(conn, settings):
    client = TestClient(create_app(settings, LLM(settings, happy_client()), conn))
    for path in ("/", "/chat", "/console", "/metrics", "/feed"):
        assert client.get(path).status_code == 200, path
    resp = client.post(
        "/chat/send", data={"text": "What's our limit?", "account": "Helvetia Payments", "channel": "chat"}
    )
    assert resp.status_code == 200 and "KB-008" in resp.text
    assert client.get("/console/1").status_code == 200
    assert "Reasoning trace" in client.get("/console/1").text
