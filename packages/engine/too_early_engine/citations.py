"""Citation enforcement: unsourced claims are dropped, quotes must be verbatim."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable
from typing import TypeVar
from urllib.parse import urlparse

from .text import numbers_in

T = TypeVar("T")

_QUOTE_MAP = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "..."})
_SPACE = re.compile(r"\s+")


def is_source_url(url: object) -> bool:
    if not isinstance(url, str) or len(url) > 2048:
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and "." in (parsed.hostname or "")


def normalize_for_match(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTE_MAP)
    return _SPACE.sub(" ", text).strip().casefold()


def verify_quote(quote: str | None, sources: Iterable[str | None]) -> str | None:
    """Return the quote only if it is a verbatim substring of some source text."""
    if not quote or len(quote.strip()) < 8:
        return None
    needle = normalize_for_match(quote).strip("\"' ")
    for text in sources:
        if text and needle in normalize_for_match(text):
            return quote.strip()
    return None


def adds_no_new_facts(text: str, facts: str) -> bool:
    """Generated prose may only use numbers that already appear in the facts.

    Numbers (years, prices, percentages) are the claims most often invented;
    a prose line that introduces one not present in the ledger is rejected.
    """
    return numbers_in(text) <= numbers_in(facts)


def keep_sourced(items: Iterable[T], url_of: Callable[[T], object]) -> tuple[list[T], int]:
    """Split items into (kept, dropped_count) by whether they carry a usable source URL."""
    kept: list[T] = []
    dropped = 0
    for item in items:
        if is_source_url(url_of(item)):
            kept.append(item)
        else:
            dropped += 1
    return kept, dropped
