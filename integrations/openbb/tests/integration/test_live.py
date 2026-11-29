"""Live test against the free CrowdWisdom Trading API (skipped by default).

Run: pytest -m live tests/integration

Uses 2 of the 50 free calls a day per IP (1 daily + 1 weekly for AAPL).
"""

from __future__ import annotations

import asyncio

import pytest

from openbb_crowdwisdom.models.crowd_sentiment import (
    CrowdWisdomDailySentimentFetcher,
    CrowdWisdomWeeklySentimentFetcher,
)

pytestmark = pytest.mark.live


@pytest.mark.parametrize(
    ("fetcher", "cycle"),
    [(CrowdWisdomDailySentimentFetcher, "daily"), (CrowdWisdomWeeklySentimentFetcher, "weekly")],
)
def test_live_aapl(fetcher, cycle):
    rows = asyncio.run(fetcher.fetch_data({"symbol": "AAPL"}, None))
    assert len(rows) == 1
    row = rows[0]
    assert row.symbol == "AAPL"
    assert row.cycle == cycle
    assert -100 <= row.crowd_sentiment_score <= 100
    assert row.pro_traders >= 0
    assert row.date is not None
