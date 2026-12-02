"""Render the text blocks we send to Claude. Deterministic, so recordings replay exactly."""

from app.kb import Article


def crm_block(account: dict) -> str:
    return (
        '<crm_context source="CRM (mock)">\n'
        f"account: {account['name']}\ntier: {account['tier']}\nregion: {account['region']}\n"
        f"csm: {account['csm']}\nsegment: {account['segment']}\n</crm_context>"
    )


def conversation_block(history: list[dict], channel: str) -> str:
    lines = [f'<conversation channel="{channel}">']
    for m in history:
        lines.append(f'<message author="{m["author"]}">\n{m["text"]}\n</message>')
    lines.append("</conversation>")
    return "\n".join(lines)


def articles_block(articles: list[Article]) -> str:
    if not articles:
        return "<articles>none</articles>"
    parts = [f'<article id="{a.id}" title="{a.title}" product="{a.product}">\n{a.body}\n</article>' for a in articles]
    return "<articles>\n" + "\n".join(parts) + "\n</articles>"
