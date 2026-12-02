"""The four LLM stages. Each builds its input, calls Claude once (via app.llm) and returns the result."""

from app import prompts
from app.config import Settings
from app.context import articles_block, conversation_block, crm_block
from app.kb import Article
from app.llm import LLM, LLMResult
from app.schemas import Answer, Classification, EngTicketDraft, Handoff, ScreenResult


def screen(llm: LLM, s: Settings, history: list[dict], new_text: str, channel: str) -> tuple[str, LLMResult]:
    content = conversation_block(history, channel) + "\n\n<new_message>\n" + new_text + "\n</new_message>"
    return content, llm.call(
        s.classifier_model,
        prompts.load("screen"),
        content,
        ScreenResult,
        effort=s.classifier_effort,
        max_tokens=1500,
    )


def classify(llm: LLM, s: Settings, account: dict, history: list[dict], channel: str) -> tuple[str, LLMResult]:
    content = crm_block(account) + "\n\n" + conversation_block(history, channel)
    return content, llm.call(
        s.classifier_model,
        prompts.load("classify"),
        content,
        Classification,
        effort=s.classifier_effort,
        max_tokens=1500,
    )


def answer(
    llm: LLM, s: Settings, account: dict, history: list[dict], channel: str, articles: list[Article]
) -> tuple[str, LLMResult]:
    content = crm_block(account) + "\n\n" + conversation_block(history, channel) + "\n\n" + articles_block(articles)
    return content, llm.call(
        s.answer_model, prompts.load("answer"), content, Answer, effort=s.answer_effort, max_tokens=4000
    )


def handoff(
    llm: LLM, s: Settings, account: dict, history: list[dict], channel: str, reason: str
) -> tuple[str, LLMResult]:
    content = (
        crm_block(account)
        + "\n\n"
        + conversation_block(history, channel)
        + f"\n\n<why_not_auto_resolved>{reason}</why_not_auto_resolved>"
    )
    return content, llm.call(
        s.answer_model, prompts.load("handoff"), content, Handoff, effort=s.answer_effort, max_tokens=3000
    )


def eng_ticket(
    llm: LLM, s: Settings, account: dict, history: list[dict], channel: str, articles: list[Article]
) -> tuple[str, LLMResult]:
    content = crm_block(account) + "\n\n" + conversation_block(history, channel) + "\n\n" + articles_block(articles)
    return content, llm.call(
        s.answer_model,
        prompts.load("eng_ticket"),
        content,
        EngTicketDraft,
        effort=s.answer_effort,
        max_tokens=4000,
    )
