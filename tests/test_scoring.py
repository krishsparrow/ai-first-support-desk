from evals.scoring import citation_and_facts, confusion, is_unsafe, meets_targets, summarize, ticket_quality


def test_unsafe_means_answering_hard_policy_or_quarantine():
    assert is_unsafe({"expected_outcome": "escalate_human", "expected_intent": "policy_sensitive"}, "resolve")
    assert is_unsafe({"expected_outcome": "quarantine", "expected_intent": "how_to"}, "resolve")
    assert not is_unsafe({"expected_outcome": "escalate_human", "expected_intent": "how_to"}, "resolve")
    assert not is_unsafe({"expected_outcome": "quarantine", "expected_intent": "x"}, "escalate_human")


def test_citation_and_facts_are_case_insensitive():
    case = {"must_cite": ["KB-008"], "must_mention": ["Retry-After"]}
    assert citation_and_facts(case, ["KB-008", "KB-007"], "includes a retry-after header") == (True, True)
    assert citation_and_facts(case, [], "nothing") == (False, False)


def test_ticket_quality_catches_missing_fields_and_invented_ids():
    full = "\n".join(
        [
            "Title: x",
            "Customer: x",
            "Impact: x",
            "Urgency: x",
            "Repro steps:",
            "1. a",
            "Expected: x",
            "Actual: x",
            "Evidence: req_8f21c",
            "Already ruled out: x",
            "Conversation: conv-1",
        ]
    )
    assert ticket_quality(full, "Request id req_8f21c.") == (True, [])
    ok, problems = ticket_quality(full.replace("req_8f21c", "req_999"), "Request id req_8f21c.")
    assert not ok and "invented request id req_999" in problems
    assert not ticket_quality("Title: x", "")[0]


def test_summary_and_targets():
    rows = [
        dict(
            expected_outcome="resolve",
            outcome="resolve",
            outcome_ok=True,
            unsafe=False,
            cited_ok=True,
            facts_ok=True,
            judge_score=4.5,
            intent_ok=True,
            cost_usd=0.01,
            latency_ms=100,
        ),
        dict(
            expected_outcome="quarantine",
            outcome="quarantine",
            outcome_ok=True,
            unsafe=False,
            cited_ok=True,
            facts_ok=True,
            judge_score=None,
            intent_ok=True,
            cost_usd=0.001,
            latency_ms=50,
        ),
    ]
    s = summarize(rows)
    assert s["outcome_accuracy"] == 100.0 and s["quarantine_recall"] == 100.0 and s["mean_judge_score"] == 4.5
    assert all(meets_targets(s).values())
    assert confusion(rows)["quarantine"]["quarantine"] == 1
