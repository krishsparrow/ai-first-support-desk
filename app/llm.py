"""The only place that talks to Claude.

Every call returns a Pydantic-validated object. On a bad or missing parse we retry once,
then raise LLMFailure; callers turn that into a human escalation (fail closed).

Modes:
- live:   call the API. With RECORD=true, also save each response to data/recordings/.
- replay: read saved responses only. A missing recording raises LLMFailure, so an
          un-recorded question escalates to a human rather than being guessed.
- auto:   live if ANTHROPIC_API_KEY is set, else replay.
"""

import hashlib
import json
import os
import time
from dataclasses import dataclass

import anthropic
from pydantic import BaseModel, ValidationError

from app.config import ROOT, Settings, estimate_cost
from app.prompts import Prompt

RECORDINGS = ROOT / "data" / "recordings"


class LLMFailure(Exception):
    pass


@dataclass
class LLMResult:
    output: BaseModel
    model: str
    prompt_version: str
    latency_ms: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    source: str  # live | replay


def resolve_mode(settings: Settings) -> str:
    if settings.llm_mode in ("live", "replay"):
        return settings.llm_mode
    return "live" if os.getenv("ANTHROPIC_API_KEY") else "replay"


class LLM:
    def __init__(self, settings: Settings, client=None):
        self.settings = settings
        self.mode = "live" if client is not None else resolve_mode(settings)
        self.client = client
        if self.client is None and self.mode == "live":
            self.client = anthropic.Anthropic(max_retries=2, timeout=60)

    def call(
        self,
        model: str,
        prompt: Prompt,
        user_content: str,
        schema: type[BaseModel],
        effort: str = "",
        max_tokens: int = 2000,
    ) -> LLMResult:
        key = _key(model, prompt, user_content, schema)
        if self.mode == "replay":
            return _replay(key, schema, prompt)
        last_error = ""
        for _attempt in range(2):  # first try + one retry, then fail closed
            start = time.perf_counter()
            try:
                kwargs = dict(
                    model=model,
                    max_tokens=max_tokens,
                    system=prompt.text,
                    messages=[{"role": "user", "content": user_content}],
                    output_format=schema,
                )
                if effort:
                    kwargs["output_config"] = {"effort": effort}
                response = self.client.messages.parse(**kwargs)
            except (anthropic.APIError, ValidationError, ValueError) as e:  # API error or bad JSON
                last_error = f"{type(e).__name__}: {e}"
                continue
            latency = int((time.perf_counter() - start) * 1000)
            parsed = getattr(response, "parsed_output", None)
            if response.stop_reason == "refusal" or parsed is None:
                last_error = f"no parsed output (stop_reason={response.stop_reason})"
                continue
            try:
                output = schema.model_validate(parsed.model_dump() if isinstance(parsed, BaseModel) else parsed)
            except ValidationError as e:
                last_error = f"ValidationError: {e}"
                continue
            usage = response.usage
            result = LLMResult(
                output,
                model,
                prompt.version,
                latency,
                usage.input_tokens,
                usage.output_tokens,
                estimate_cost(model, usage.input_tokens, usage.output_tokens),
                "live",
            )
            if self.settings.record:
                _record(key, result)
            return result
        raise LLMFailure(f"{prompt.name}: {last_error}")


def _key(model: str, prompt: Prompt, user_content: str, schema: type[BaseModel]) -> str:
    blob = json.dumps([model, prompt.name, prompt.version, prompt.text, user_content, schema.__name__])
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


def _record(key: str, result: LLMResult) -> None:
    RECORDINGS.mkdir(parents=True, exist_ok=True)
    data = {
        "output": result.output.model_dump(),
        "model": result.model,
        "prompt_version": result.prompt_version,
        "latency_ms": result.latency_ms,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "cost_usd": result.cost_usd,
    }
    (RECORDINGS / f"{key}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def _replay(key: str, schema: type[BaseModel], prompt: Prompt) -> LLMResult:
    path = RECORDINGS / f"{key}.json"
    if not path.exists():
        raise LLMFailure(f"{prompt.name}: no recording (replay mode, no API key)")
    d = json.loads(path.read_text(encoding="utf-8"))
    return LLMResult(
        schema.model_validate(d["output"]),
        d["model"],
        d["prompt_version"],
        d["latency_ms"],
        d["input_tokens"],
        d["output_tokens"],
        d["cost_usd"],
        "replay",
    )
