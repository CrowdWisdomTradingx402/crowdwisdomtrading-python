"""Unit tests for openbb-crowdwisdom (mocked HTTP, no network)."""

from __future__ import annotations

import asyncio
import warnings
from datetime import date

import pytest
from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.utils.errors import EmptyDataError

from openbb_crowdwisdom import crowdwisdom_provider
from openbb_crowdwisdom.models import crowd_sentiment as model
from openbb_crowdwisdom.utils import helpers

DAILY_AAPL = {
    "data": {
        "ticker": "AAPL",
        "cycle": "daily",
        "date": "2026-11-27",
        "ProCrowdSentimentScore": 42.5,
        "ProTraders": 158,
        "upgrade": "paid route text",
        "learn_more": "https://crowdwisdomtrading.com/x402",
    },
    "as_of": "2026-11-27",
    "disclaimer": "research only",
}


def _fake(responses: dict[str, tuple[int, object]], calls: list[str]):
    async def fake_get_json(url, **kwargs):
        calls.append(url)
        for key, value in responses.items():
            if url.endswith(key):
                return value
        return 404, {"error": {"code": "NO_DATA"}}

    return fake_get_json


@pytest.fixture
def calls(monkeypatch):
    seen: list[str] = []
    return seen


def run(coro):
    return asyncio.run(coro)


# ---------- provider / registration ----------


def test_provider_registration():
    assert crowdwisdom_provider.name == "crowdwisdom"
    assert crowdwisdom_provider.credentials == []
    assert set(crowdwisdom_provider.fetcher_dict) == {
        "CrowdWisdomDailySentiment",
        "CrowdWisdomWeeklySentiment",
    }
    for fetcher in crowdwisdom_provider.fetcher_dict.values():
        assert fetcher.require_credentials is False


def test_entry_points_in_pyproject():
    import tomllib
    from pathlib import Path

    cfg = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())
    eps = cfg["project"]["entry-points"]
    assert eps["openbb_provider_extension"]["crowdwisdom"] == "openbb_crowdwisdom:crowdwisdom_provider"
    assert eps["openbb_core_extension"]["crowdwisdom"] == "openbb_crowdwisdom.crowdwisdom_router:router"


# ---------- URL building ----------


@pytest.mark.parametrize(
    ("symbol", "cycle", "suffix"),
    [
        ("aapl", "daily", "/daily/AAPL"),
        ("BTC-USD", "weekly", "/weekly/BTC-USD"),
        ("GC=F", "daily", "/daily/GC%3DF"),
        ("^SPX", "daily", "/daily/%5ESPX"),
        ("EURUSD=X", "weekly", "/weekly/EURUSD%3DX"),
    ],
)
def test_build_url(symbol, cycle, suffix):
    assert helpers.build_url(symbol, cycle) == helpers.BASE_URL + suffix


# ---------- query params ----------


def test_query_cleans_and_dedupes_symbols():
    q = model.CrowdSentimentQueryParams(symbol=" aapl, msft ,AAPL")
    assert q.symbol == "AAPL,MSFT"
    q2 = model.CrowdSentimentQueryParams(symbol=["spy", "qqq"])
    assert q2.symbol == "SPY,QQQ"


def test_query_rejects_empty_and_too_many():
    with pytest.raises(ValueError):
        model.CrowdSentimentQueryParams(symbol=" , ")
    with pytest.raises(ValueError):
        model.CrowdSentimentQueryParams(symbol=",".join(f"T{i}" for i in range(11)))


# ---------- fetchers ----------


def test_daily_fetch_maps_fields(monkeypatch, calls):
    monkeypatch.setattr(helpers, "get_json", _fake({"/daily/AAPL": (200, DAILY_AAPL)}, calls))
    rows = run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "AAPL"}, {}))
    assert calls == [helpers.BASE_URL + "/daily/AAPL"]
    assert len(rows) == 1
    row = rows[0]
    assert isinstance(row, model.CrowdSentimentData)
    assert row.symbol == "AAPL"
    assert row.cycle == "daily"
    assert row.date == date(2026, 11, 27)
    assert row.crowd_sentiment_score == 42.5
    assert row.pro_traders == 158
    assert row.low_coverage is False
    dumped = row.model_dump()
    assert "upgrade" not in dumped and "learn_more" not in dumped


def test_weekly_fetch_uses_weekly_route_and_low_coverage(monkeypatch, calls):
    body = {
        "data": {"ticker": "GC=F", "cycle": "weekly", "date": "2026-11-23",
                 "ProCrowdSentimentScore": -12, "ProTraders": 7, "low_coverage": True},
    }
    monkeypatch.setattr(helpers, "get_json", _fake({"/weekly/GC%3DF": (200, body)}, calls))
    rows = run(model.CrowdWisdomWeeklySentimentFetcher.fetch_data({"symbol": "gc=f"}, None))
    assert calls == [helpers.BASE_URL + "/weekly/GC%3DF"]
    assert rows[0].cycle == "weekly"
    assert rows[0].low_coverage is True
    assert rows[0].pro_traders == 7


def test_low_coverage_flag_at_top_level(monkeypatch, calls):
    body = {"data": {"ticker": "XYZ", "cycle": "daily", "date": "2026-11-27",
                     "ProCrowdSentimentScore": 50, "ProTraders": 3}, "low_coverage": True}
    monkeypatch.setattr(helpers, "get_json", _fake({"/daily/XYZ": (200, body)}, calls))
    rows = run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "XYZ"}, None))
    assert rows[0].low_coverage is True


def test_multiple_symbols_skip_404_with_warning(monkeypatch, calls):
    monkeypatch.setattr(helpers, "get_json", _fake({"/daily/AAPL": (200, DAILY_AAPL)}, calls))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rows = run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "AAPL,ZZZZ"}, None))
    assert [r.symbol for r in rows] == ["AAPL"]
    assert len(calls) == 2
    assert any("ZZZZ" in str(w.message) for w in caught)


def test_all_404_raises_empty_data(monkeypatch, calls):
    monkeypatch.setattr(helpers, "get_json", _fake({}, calls))
    with pytest.raises(EmptyDataError):
        run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "ZZZZ"}, None))


def test_429_raises_free_limit(monkeypatch, calls):
    monkeypatch.setattr(
        helpers, "get_json",
        _fake({"/daily/AAPL": (429, {"error": {"code": "FREE_LIMIT_REACHED"}})}, calls),
    )
    with pytest.raises(helpers.FreeLimitReachedError, match="50 calls a day"):
        run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "AAPL"}, None))


def test_other_error_raises_openbb_error(monkeypatch, calls):
    monkeypatch.setattr(
        helpers, "get_json", _fake({"/daily/AAPL": (500, {"error": "boom"})}, calls)
    )
    with pytest.raises(OpenBBError, match="HTTP 500"):
        run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "AAPL"}, None))


def test_score_out_of_range_is_rejected(monkeypatch, calls):
    body = {"data": {"ticker": "AAPL", "cycle": "daily", "date": "2026-11-27",
                     "ProCrowdSentimentScore": 150, "ProTraders": 10}}
    monkeypatch.setattr(helpers, "get_json", _fake({"/daily/AAPL": (200, body)}, calls))
    with pytest.raises(Exception):
        run(model.CrowdWisdomDailySentimentFetcher.fetch_data({"symbol": "AAPL"}, None))


def test_get_json_sends_user_agent_and_no_key(monkeypatch):
    """The real helper goes through openbb_core's amake_request with a plain UA, no auth header."""
    seen = {}

    async def fake_amake_request(url, headers=None, response_callback=None, **kwargs):
        seen["url"], seen["headers"] = url, headers
        return {"status": 200, "body": DAILY_AAPL}

    import openbb_core.provider.utils.helpers as core_helpers

    monkeypatch.setattr(core_helpers, "amake_request", fake_amake_request)
    status, body = run(helpers.get_json(helpers.build_url("AAPL", "daily")))
    assert status == 200 and body == DAILY_AAPL
    assert seen["headers"]["User-Agent"].startswith("openbb-crowdwisdom/")
    assert not any(k.lower() in ("authorization", "x-api-key", "x-payment") for k in seen["headers"])
