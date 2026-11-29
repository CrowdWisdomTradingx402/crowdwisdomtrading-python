"""CrowdWisdom Trading crowd sentiment model (daily and weekly).

No OpenBB standard model covers crowd sentiment, so this is a custom model:
``CrowdSentimentQueryParams`` -> ``CrowdSentimentData`` with one fetcher per cycle.
"""

from __future__ import annotations

import asyncio
import warnings
from datetime import date as dateType
from typing import Any

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.fetcher import Fetcher
from openbb_core.provider.abstract.query_params import QueryParams
from openbb_core.provider.utils.errors import EmptyDataError
from pydantic import Field, field_validator

from openbb_crowdwisdom.utils.helpers import (
    Cycle,
    NoCrowdDataError,
    fetch_sentiment,
)

MAX_SYMBOLS = 10


class CrowdSentimentQueryParams(QueryParams):
    """CrowdWisdom Trading crowd sentiment query.

    Source: https://www.crowdwisdomtrading.com/x402
    """

    __json_schema_extra__ = {"symbol": {"multiple_items_allowed": True}}

    symbol: str = Field(
        description=(
            "Ticker symbol, e.g. AAPL (US stock), SPY (ETF), BTC-USD (crypto), GC=F (futures), "
            f"^SPX (index) or EURUSD=X (FX). Up to {MAX_SYMBOLS} comma-separated symbols; "
            "each symbol is one call against the free limit (50 a day per IP)."
        ),
    )

    @field_validator("symbol", mode="before")
    @classmethod
    def _clean_symbol(cls, v: Any) -> str:
        items = v if isinstance(v, list) else str(v).split(",")
        symbols = [str(s).strip().upper() for s in items if str(s).strip()]
        if not symbols:
            raise ValueError("symbol is required, e.g. 'AAPL'.")
        if len(symbols) > MAX_SYMBOLS:
            raise ValueError(f"At most {MAX_SYMBOLS} symbols per request.")
        return ",".join(dict.fromkeys(symbols))


class CrowdSentimentData(Data):
    """CrowdWisdom Trading crowd sentiment for one ticker."""

    __alias_dict__ = {
        "symbol": "ticker",
        "crowd_sentiment_score": "ProCrowdSentimentScore",
        "pro_traders": "ProTraders",
    }

    symbol: str = Field(description="Ticker symbol.")
    cycle: str = Field(description="'daily' or 'weekly'.")
    date: dateType = Field(description="Session date the score belongs to.")
    crowd_sentiment_score: float = Field(
        description=(
            "ProCrowdSentimentScore: -100 = every pro trader short, 0 = split, "
            "+100 = every pro trader long."
        ),
        ge=-100,
        le=100,
    )
    pro_traders: int = Field(
        description="Number of distinct pro traders behind the score.", ge=0
    )
    low_coverage: bool = Field(
        default=False,
        description="True when fewer than 10 pro traders are behind the score.",
    )


async def _extract(
    query: CrowdSentimentQueryParams, cycle: Cycle, **kwargs: Any
) -> list[dict]:
    """Call the free route once per symbol; skip 404 symbols with a warning."""
    symbols = query.symbol.split(",")
    # only forward the user's request_timeout preference to the HTTP helper
    extra = {"preferences": kwargs["preferences"]} if kwargs.get("preferences") else {}
    results = await asyncio.gather(
        *(fetch_sentiment(s, cycle, **extra) for s in symbols),
        return_exceptions=True,
    )
    rows: list[dict] = []
    for res in results:
        if isinstance(res, NoCrowdDataError):
            warnings.warn(str(res))
            continue
        if isinstance(res, BaseException):
            raise res
        rows.append(res)
    if not rows:
        raise EmptyDataError(
            f"CrowdWisdom Trading has no {cycle} crowd sentiment for {query.symbol}."
        )
    return rows


_KEEP = ("ticker", "cycle", "date", "ProCrowdSentimentScore", "ProTraders", "low_coverage")


def _transform(data: list[dict]) -> list[CrowdSentimentData]:
    """Keep the documented fields only (drops upsell links)."""
    out = []
    for row in data:
        clean = {k: row[k] for k in _KEEP if k in row and row[k] is not None}
        clean["low_coverage"] = bool(clean.get("low_coverage", False))
        out.append(CrowdSentimentData.model_validate(clean))
    return out


class CrowdWisdomDailySentimentFetcher(
    Fetcher[CrowdSentimentQueryParams, list[CrowdSentimentData]]
):
    """Latest daily crowd sentiment from CrowdWisdom Trading."""

    require_credentials = False

    @staticmethod
    def transform_query(params: dict[str, Any]) -> CrowdSentimentQueryParams:
        """Transform the query parameters."""
        return CrowdSentimentQueryParams(**params)

    @staticmethod
    async def aextract_data(
        query: CrowdSentimentQueryParams,
        credentials: dict[str, str] | None,
        **kwargs: Any,
    ) -> list[dict]:
        """Call the free daily route for each symbol."""
        return await _extract(query, "daily", **kwargs)

    @staticmethod
    def transform_data(
        query: CrowdSentimentQueryParams, data: list[dict], **kwargs: Any
    ) -> list[CrowdSentimentData]:
        """Transform the raw rows into CrowdSentimentData."""
        return _transform(data)


class CrowdWisdomWeeklySentimentFetcher(
    Fetcher[CrowdSentimentQueryParams, list[CrowdSentimentData]]
):
    """Latest weekly crowd sentiment from CrowdWisdom Trading."""

    require_credentials = False

    @staticmethod
    def transform_query(params: dict[str, Any]) -> CrowdSentimentQueryParams:
        """Transform the query parameters."""
        return CrowdSentimentQueryParams(**params)

    @staticmethod
    async def aextract_data(
        query: CrowdSentimentQueryParams,
        credentials: dict[str, str] | None,
        **kwargs: Any,
    ) -> list[dict]:
        """Call the free weekly route for each symbol."""
        return await _extract(query, "weekly", **kwargs)

    @staticmethod
    def transform_data(
        query: CrowdSentimentQueryParams, data: list[dict], **kwargs: Any
    ) -> list[CrowdSentimentData]:
        """Transform the raw rows into CrowdSentimentData."""
        return _transform(data)
