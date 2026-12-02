"""Load the knowledge base from kb/*.md (small header + markdown body)."""

from dataclasses import dataclass
from functools import cache

from app.config import ROOT


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    product: str
    body: str


@cache
def load_kb() -> dict[str, Article]:
    articles = {}
    for path in sorted((ROOT / "kb").glob("KB-*.md")):
        _, header, body = path.read_text(encoding="utf-8").split("---", 2)
        meta = {k.strip(): v.strip() for k, v in (line.split(":", 1) for line in header.strip().splitlines())}
        articles[meta["id"]] = Article(meta["id"], meta["title"], meta["product"], body.strip())
    return articles
