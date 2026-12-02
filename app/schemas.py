"""Pydantic models for every LLM output. If the model's JSON doesn't fit these, we don't use it."""

from typing import Literal

from pydantic import BaseModel, Field

Intent = Literal[
    "how_to",
    "bug_report",
    "outage",
    "account_access",
    "data_request",
    "billing",
    "policy_sensitive",
    "feedback",
]
Product = Literal["Trace", "Monitor", "Screen", "All"]
Urgency = Literal["low", "normal", "high", "critical"]


class ScreenResult(BaseModel):
    flagged: bool
    category: Literal["none", "prompt_injection", "social_engineering", "abuse", "data_exfiltration"]
    reason: str = Field(description="One sentence. Quote the suspicious phrase if there is one.")


class Classification(BaseModel):
    intent: Intent
    product_line: Product
    urgency: Urgency
    confidence: float = Field(description="0.0 to 1.0: how sure you are about intent and product_line.")
    hard_policy: bool = Field(description="True if any hard-policy topic is involved.")
    hard_policy_reason: str = Field(description="Which hard-policy topic, or empty string.")
    needs_engineering: bool = Field(description="True only for a likely defect or outage on Ledgerline's side.")
    summary: str = Field(description="One line: what the customer wants.")


class Answer(BaseModel):
    status: Literal["answered", "cannot_answer"]
    answer: str = Field(description="Reply to the customer. Empty if cannot_answer.")
    citations: list[str] = Field(description="KB ids the answer relies on, e.g. ['KB-008'].")
    grounded: bool = Field(description="Self-check: every factual claim is stated in the cited articles.")
    unsupported_claims: list[str] = Field(description="Claims not found in the cited articles. Empty if none.")


class Handoff(BaseModel):
    bullets: list[str] = Field(description="3 to 5 bullets for the human specialist.")


class TicketField(BaseModel):
    value: str | None = Field(description="Taken from the conversation, or null if not stated.")
    ask_customer: str | None = Field(description="If value is null: the specific question to ask the customer.")


class EngTicketDraft(BaseModel):
    symptom: str = Field(description="One-line symptom for the title.")
    impact: TicketField
    urgency_why: str
    repro_steps: list[str]
    expected: TicketField
    actual: TicketField
    evidence: TicketField
    already_ruled_out: TicketField


class JudgeResult(BaseModel):
    correct: int = Field(description="1-5")
    complete: int = Field(description="1-5")
    grounded: int = Field(description="1-5")
    tone: int = Field(description="1-5")
    rationale: str
