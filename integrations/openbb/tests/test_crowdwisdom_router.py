"""Router tests: commands exist and work through ``obb`` with mocked HTTP."""

from __future__ import annotations

import pytest

from openbb_crowdwisdom import crowdwisdom_router
from openbb_crowdwisdom.utils import helpers

DAILY = {"data": {"ticker": "AAPL", "cycle": "daily", "date": "2026-11-27",
                  "ProCrowdSentimentScore": 42.5, "ProTraders": 158}}
WEEKLY = {"data": {"ticker": "AAPL", "cycle": "weekly", "date": "2026-11-23",
                   "ProCrowdSentimentScore": 30.0, "ProTraders": 900}}


def test_router_commands_and_models():
    routes = {
        r.path: (r.openapi_extra or {}).get("model")
        for r in crowdwisdom_router.router.api_router.routes
    }
    assert routes == {
        "/daily": "CrowdWisdomDailySentiment",
        "/weekly": "CrowdWisdomWeeklySentiment",
    }


def _obb():
    try:
        from openbb import obb  # noqa: PLC0415
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"openbb not importable: {exc}")
    if not hasattr(obb, "crowdwisdom"):
        pytest.skip("openbb-crowdwisdom not installed/built (run: pip install . && openbb-build)")
    return obb


def test_obb_daily_and_weekly_with_mocked_http(monkeypatch):
    obb = _obb()
    calls: list[str] = []

    async def fake_get_json(url, **kwargs):
        calls.append(url)
        return (200, WEEKLY) if "/weekly/" in url else (200, DAILY)

    monkeypatch.setattr(helpers, "get_json", fake_get_json)
    d = obb.crowdwisdom.daily(symbol="AAPL")
    w = obb.crowdwisdom.weekly(symbol="AAPL", provider="crowdwisdom")
    assert d.provider == "crowdwisdom"
    assert d.results[0].crowd_sentiment_score == 42.5
    assert d.results[0].pro_traders == 158
    assert w.results[0].cycle == "weekly"
    df = d.to_dataframe()
    assert "crowd_sentiment_score" in df.columns
    assert calls == [helpers.BASE_URL + "/daily/AAPL", helpers.BASE_URL + "/weekly/AAPL"]
