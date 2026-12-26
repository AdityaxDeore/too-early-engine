from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from too_early_engine.pricing import DEFAULT_PRICES, GEMINI_AS_OF, OPENAI_AS_OF, Price

# Latest timezone is UTC+14; dates are written in the author's local day, so allow that skew.
LATEST_LOCAL_DAY = (datetime.now(UTC) + timedelta(hours=14)).date()
NON_LOCAL = {model: price for model, price in DEFAULT_PRICES.items() if price.input_per_mtok or price.output_per_mtok}


@pytest.mark.parametrize("model", sorted(NON_LOCAL))
def test_row_has_source_and_past_date(model: str) -> None:
    price = NON_LOCAL[model]
    assert price.source.startswith("https://"), model
    assert date.fromisoformat(price.as_of) <= LATEST_LOCAL_DAY, model


def test_unverified_openai_rows_keep_stale_date() -> None:
    assert OPENAI_AS_OF == "2025-10-01"
    for model in ("gpt-4o", "gpt-4o-mini"):
        assert DEFAULT_PRICES[model].as_of == OPENAI_AS_OF


def test_gemini_rows_verified_on_dec_2026_pass() -> None:
    for model in ("gemini-2.5-flash", "gemini-2.5-pro"):
        price: Price = DEFAULT_PRICES[model]
        assert price.as_of == GEMINI_AS_OF == "2026-12-27"
