"""BM25 over paragraph chunks of the KB. Filter by product line, fall back to the whole KB."""

import re
from functools import cache

from rank_bm25 import BM25Okapi

from app.kb import Article, load_kb

STOPWORDS = set(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "of",
        "to",
        "in",
        "on",
        "for",
        "is",
        "are",
        "be",
        "it",
        "i",
        "we",
        "our",
        "you",
        "your",
        "my",
        "can",
        "do",
        "does",
        "how",
        "what",
        "with",
        "at",
        "this",
        "that",
        "from",
        "by",
        "as",
        "was",
        "were",
        "will",
        "have",
        "has",
        "any",
        "there",
        "support",
    ]
)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


@cache
def _chunks() -> list[tuple[str, str]]:
    """(article_id, chunk_text). Each paragraph carries the title so short chunks still match."""
    out = []
    for art in load_kb().values():
        for para in art.body.split("\n\n"):
            if para.strip():
                out.append((art.id, f"{art.title}. {para.strip()}"))
    return out


def retrieve(query: str, product_line: str, k: int = 3) -> list[Article]:
    kb = load_kb()
    chunks = _chunks()
    allowed = [c for c in chunks if product_line in ("All", "") or kb[c[0]].product in (product_line, "All")]
    ids = _rank(allowed, query, k)
    if not ids:  # nothing matched inside the product line: search everything
        ids = _rank(chunks, query, k)
    return [kb[i] for i in ids]


def _rank(chunks: list[tuple[str, str]], query: str, k: int) -> list[str]:
    if not chunks:
        return []
    bm25 = BM25Okapi([tokenize(text) for _, text in chunks])
    scores = bm25.get_scores(tokenize(query))
    ranked = sorted(zip(scores, (cid for cid, _ in chunks), strict=True), key=lambda x: -x[0])
    ids: list[str] = []
    for score, cid in ranked:
        if score <= 0:
            break
        if cid not in ids:
            ids.append(cid)
        if len(ids) == k:
            break
    return ids
