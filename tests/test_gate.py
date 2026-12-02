from app.gate import after_answer, before_answer
from tests.fakes import answer, classification


def test_routine_question_goes_to_answer():
    assert before_answer(classification(), 0.75) is None


def test_hard_policy_flag_escalates_even_with_high_confidence():
    d = before_answer(classification(intent="how_to", hard_policy=True, hard_policy_reason="attribution"), 0.75)
    assert d.outcome == "escalate_human" and "attribution" in d.reason


def test_hard_policy_intents_always_escalate():
    for intent in ("policy_sensitive", "billing", "data_request", "account_access"):
        assert before_answer(classification(intent=intent), 0.75).outcome == "escalate_human"


def test_engineering_issue_goes_to_eng():
    assert before_answer(classification(intent="bug_report", needs_engineering=True), 0.75).outcome == "escalate_eng"
    assert before_answer(classification(intent="outage"), 0.75).outcome == "escalate_eng"


def test_customer_side_issue_goes_to_specialist_not_eng():
    d = before_answer(classification(intent="bug_report", needs_engineering=False), 0.75)
    assert d.outcome == "escalate_human"


def test_low_confidence_escalates():
    d = before_answer(classification(confidence=0.5), 0.75)
    assert d.outcome == "escalate_human" and d.reason.startswith("low_confidence")


def test_answer_must_cite_retrieved_article():
    assert after_answer(answer(), ["KB-008"]).outcome == "resolve"
    assert after_answer(answer(citations=[]), ["KB-008"]).reason == "missing_citation"
    assert after_answer(answer(citations=["KB-099"]), ["KB-008"]).reason == "citation_not_in_retrieved_articles"


def test_cannot_answer_and_ungrounded_escalate():
    assert after_answer(answer(status="cannot_answer", answer=""), ["KB-008"]).reason == "no_kb_answer"
    assert after_answer(answer(grounded=False), ["KB-008"]).reason == "failed_groundedness_check"
    assert after_answer(answer(unsupported_claims=["SLA is 99.99%"]), ["KB-008"]).outcome == "escalate_human"
