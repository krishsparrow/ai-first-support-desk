"""The auto-resolve gate. Plain Python, no LLM: every rule here can be read out loud to Legal."""

from dataclasses import dataclass

from app.schemas import Answer, Classification

HARD_POLICY_INTENTS = {"policy_sensitive", "billing", "data_request", "account_access"}
ISSUE_INTENTS = {"bug_report", "outage"}


@dataclass
class GateDecision:
    outcome: str  # resolve | escalate_human | escalate_eng
    reason: str


def before_answer(c: Classification, threshold: float) -> GateDecision | None:
    """Rules that decide without an answer. None means: go ahead and draft an answer."""
    if c.hard_policy or c.intent in HARD_POLICY_INTENTS:
        return GateDecision("escalate_human", f"hard_policy: {c.hard_policy_reason or c.intent}")
    if c.needs_engineering or c.intent == "outage":
        return GateDecision("escalate_eng", f"engineering: {c.intent}")
    if c.intent in ISSUE_INTENTS:
        return GateDecision("escalate_human", "issue_needs_specialist")
    if c.confidence < threshold:
        return GateDecision("escalate_human", f"low_confidence: {c.confidence:.2f} < {threshold:.2f}")
    return None


def after_answer(a: Answer, retrieved_ids: list[str]) -> GateDecision:
    """An answer may auto-resolve only if it answered, cited retrieved articles, and passed its self-check."""
    if a.status != "answered" or not a.answer.strip():
        return GateDecision("escalate_human", "no_kb_answer")
    if not a.citations:
        return GateDecision("escalate_human", "missing_citation")
    if any(c not in retrieved_ids for c in a.citations):
        return GateDecision("escalate_human", "citation_not_in_retrieved_articles")
    if not a.grounded or a.unsupported_claims:
        return GateDecision("escalate_human", "failed_groundedness_check")
    return GateDecision("resolve", "passed_all_checks")
