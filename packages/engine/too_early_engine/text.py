"""Tokenisation, light stemming and token estimates (stdlib only)."""

from __future__ import annotations

import math
import re

_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

STOPWORDS = frozenset(
    """a an and are as at be been but by can could did do does for from had has have
    how i if in into is it its just like make more most my no not of on or our out so
    some such than that the their them then there these they this to too up use used
    using very was we were what when where which who why will with would you your app
    idea based new thing things""".split()
)


def stem(word: str) -> str:
    """Tiny suffix stripper: enough to unify plurals and common verb forms."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suffix, repl in (("sses", "ss"), ("ies", "y"), ("ing", ""), ("ed", ""), ("ion", "")):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)] + repl
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase, split on words (hyphenated parts split too), drop stopwords, stem."""
    out: list[str] = []
    for raw in _WORD.findall(text.lower()):
        for part in raw.replace("'", "").split("-"):
            if part and part not in STOPWORDS:
                out.append(stem(part))
    return out


def estimate_tokens(text: str) -> int:
    """~4 chars per token; good enough for budgeting, never zero for non-empty text."""
    return 0 if not text else max(1, math.ceil(len(text) / 4))


def truncate_to_tokens(text: str, max_tokens: int) -> str:
    limit = max(0, max_tokens) * 4
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    return (cut[:space] if space > limit // 2 else cut).rstrip() + "…"


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(text) if s.strip()]


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUMBER.findall(text)}
