"""Settings read from the environment (and .env if present). One place, no magic."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Tiny .env reader: KEY=value lines, '#' comments. Real env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.split(" #", 1)[0].split("\t#", 1)[0]  # drop trailing "# comment"
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    classifier_model: str
    answer_model: str
    classifier_effort: str
    answer_effort: str
    llm_mode: str  # live | replay | auto
    record: bool
    db_path: str
    confidence_threshold: float
    clock_override: str  # ISO timestamp, used by the demo so routing is reproducible
    slack_enabled: bool
    slack_bot_token: str
    slack_app_token: str
    slack_escalation_channel: str
    slack_default_account: str


def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        classifier_model=os.getenv("CLASSIFIER_MODEL", "claude-haiku-5-5"),
        answer_model=os.getenv("ANSWER_MODEL", "claude-sonnet-5-5"),
        classifier_effort=os.getenv("CLASSIFIER_EFFORT", ""),
        answer_effort=os.getenv("ANSWER_EFFORT", ""),
        llm_mode=os.getenv("LLM_MODE", "auto"),
        record=_bool("RECORD", False),
        db_path=os.getenv("DB_PATH", str(ROOT / "ledgerline.db")),
        confidence_threshold=float(os.getenv("CONFIDENCE_THRESHOLD", "0.75")),
        clock_override=os.getenv("CLOCK_OVERRIDE", ""),
        slack_enabled=_bool("SLACK_ENABLED", False),
        slack_bot_token=os.getenv("SLACK_BOT_TOKEN", ""),
        slack_app_token=os.getenv("SLACK_APP_TOKEN", ""),
        slack_escalation_channel=os.getenv("SLACK_ESCALATION_CHANNEL", "support-escalations"),
        slack_default_account=os.getenv("SLACK_DEFAULT_ACCOUNT", "Northwind Compliance"),
    )


# USD per million tokens (input, output). Used only for the cost estimate in audit records.
PRICING = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICING.get(model, (0.0, 0.0))
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
