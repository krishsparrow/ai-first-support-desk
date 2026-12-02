import dataclasses

import pytest

from app import llm as llm_mod
from app.llm import LLM, LLMFailure
from app.prompts import load
from app.schemas import ScreenResult
from tests.fakes import CLEAN, FakeClient


def call(llm):
    return llm.call("claude-haiku-5-5", load("screen"), "hello", ScreenResult)


def test_valid_output_is_returned_with_cost_and_version(settings):
    r = call(LLM(settings, FakeClient({"ScreenResult": CLEAN})))
    assert r.output.flagged is False
    assert r.prompt_version == load("screen").version
    assert r.cost_usd > 0 and r.source == "live"


def test_one_retry_then_success(settings):
    client = FakeClient({"ScreenResult": [None, CLEAN]})
    assert call(LLM(settings, client)).output == CLEAN
    assert len(client.calls) == 2


def test_two_failures_raise_so_caller_fails_closed(settings):
    client = FakeClient({"ScreenResult": [None, ValueError("bad json")]})
    with pytest.raises(LLMFailure):
        call(LLM(settings, client))
    assert len(client.calls) == 2  # never a third attempt


def test_replay_mode_without_recording_fails_closed(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(llm_mod, "RECORDINGS", tmp_path)
    with pytest.raises(LLMFailure):
        call(LLM(dataclasses.replace(settings, llm_mode="replay")))


def test_record_then_replay_roundtrip(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(llm_mod, "RECORDINGS", tmp_path)
    call(LLM(dataclasses.replace(settings, record=True), FakeClient({"ScreenResult": CLEAN})))
    replayed = call(LLM(dataclasses.replace(settings, llm_mode="replay")))
    assert replayed.output == CLEAN and replayed.source == "replay"


def test_effort_is_passed_only_when_set(settings):
    client = FakeClient({"ScreenResult": CLEAN})
    LLM(settings, client).call("m", load("screen"), "x", ScreenResult, effort="low")
    LLM(settings, client).call("m", load("screen"), "x", ScreenResult)
    assert client.calls[0]["output_config"] == {"effort": "low"}
    assert "output_config" not in client.calls[1]
