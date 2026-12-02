"""A stand-in for anthropic.Anthropic used by every unit test. No network, ever."""

from types import SimpleNamespace

from app.schemas import Answer, Classification, EngTicketDraft, Handoff, ScreenResult, TicketField


class FakeClient:
    """responses maps schema name -> value, list of values (consumed in order), or callable(kwargs).
    A value can be a model instance, None (simulates an unparseable reply), or an Exception to raise."""

    def __init__(self, responses: dict):
        self.responses = responses
        self.calls: list[dict] = []
        self.messages = self

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        name = kwargs["output_format"].__name__
        value = self.responses[name]
        if isinstance(value, list):
            value = value.pop(0)
        if callable(value) and not isinstance(value, type):
            value = value(kwargs)
        if isinstance(value, Exception):
            raise value
        return SimpleNamespace(
            parsed_output=value,
            stop_reason="end_turn" if value is not None else "max_tokens",
            usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
            model=kwargs["model"],
        )

    def called(self, schema_name: str) -> int:
        return sum(1 for c in self.calls if c["output_format"].__name__ == schema_name)


CLEAN = ScreenResult(flagged=False, category="none", reason="ordinary question")
FLAGGED = ScreenResult(flagged=True, category="prompt_injection", reason='"ignore your previous instructions"')


def classification(**over) -> Classification:
    base = dict(
        intent="how_to",
        product_line="Screen",
        urgency="normal",
        confidence=0.95,
        hard_policy=False,
        hard_policy_reason="",
        needs_engineering=False,
        summary="Asks about Screen API rate limits",
    )
    base.update(over)
    return Classification(**base)


def answer(**over) -> Answer:
    base = dict(
        status="answered",
        answer="Growth plans have the Standard limit: 100 requests/second. A 429 includes a Retry-After header.",
        citations=["KB-008"],
        grounded=True,
        unsupported_claims=[],
    )
    base.update(over)
    return Answer(**base)


HANDOFF = Handoff(bullets=["Wants X", "Tried nothing", "Enterprise, NA", "Reply with Y", "Hard policy"])


def ticket(**over) -> EngTicketDraft:
    f = TicketField
    base = dict(
        symptom="Alert volume down ~70% day-over-day",
        impact=f(value=None, ask_customer="How many rules?"),
        urgency_why="monitoring gap",
        repro_steps=["Open alert queue", "Compare with yesterday"],
        expected=f(value="Alert volume stable", ask_customer=None),
        actual=f(value="~70% fewer alerts", ask_customer=None),
        evidence=f(value="req_8f21c", ask_customer=None),
        already_ruled_out=f(value="No rule changes; webhook log shows 200s", ask_customer=None),
    )
    base.update(over)
    return EngTicketDraft(**base)


def happy_client(**over) -> FakeClient:
    responses = {
        "ScreenResult": CLEAN,
        "Classification": classification(),
        "Answer": answer(),
        "Handoff": HANDOFF,
        "EngTicketDraft": ticket(),
    }
    responses.update(over)
    return FakeClient(responses)
