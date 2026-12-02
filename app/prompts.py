"""Load prompts/<name>.md. Each file starts with a small header carrying its version."""

from dataclasses import dataclass
from functools import cache

from app.config import ROOT


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str


@cache
def load(name: str) -> Prompt:
    raw = (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")
    _, header, body = raw.split("---", 2)
    meta = dict(line.split(":", 1) for line in header.strip().splitlines())
    meta = {k.strip(): v.strip() for k, v in meta.items()}
    return Prompt(name=meta["name"], version=meta["version"], text=body.strip())


def all_versions() -> dict[str, str]:
    return {p.stem: load(p.stem).version for p in sorted((ROOT / "prompts").glob("*.md"))}
