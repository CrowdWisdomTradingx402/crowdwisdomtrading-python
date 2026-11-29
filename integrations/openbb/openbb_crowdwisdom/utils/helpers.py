"""HTTP helpers for the free CrowdWisdom Trading sentiment routes.

Free routes (no key, no wallet, never pay), 50 calls a day per IP per route:

* ``GET https://api.crowdwisdomtrading.com/x402/daily/{ticker}``
* ``GET https://api.crowdwisdomtrading.com/x402/weekly/{ticker}``
"""

from __future__ import annotations

from typing import Any, Literal
from urllib.parse import quote

from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.utils.errors import EmptyDataError

BASE_URL = "https://api.crowdwisdomtrading.com/x402"
DOCS_URL = "https://www.crowdwisdomtrading.com/x402"
TERMS_URL = "https://www.crowdwisdomtrading.com/api-terms"
USER_AGENT = "openbb-crowdwisdom/0.1.0"

Cycle = Literal["daily", "weekly"]


class NoCrowdDataError(EmptyDataError):
    """The API has no crowd sentiment for this ticker (HTTP 404 ``NO_DATA``)."""


class FreeLimitReachedError(OpenBBError):
    """The free limit of 50 calls a day per IP was reached (HTTP 429)."""


def build_url(symbol: str, cycle: Cycle) -> str:
    """Return the free route URL for one ticker (``^SPX`` and ``GC=F`` are URL-encoded)."""
    return f"{BASE_URL}/{cycle}/{quote(symbol.strip().upper(), safe='-.')}"


async def get_json(url: str, **kwargs: Any) -> tuple[int, Any]:
    """GET ``url`` and return ``(status, json_body)``. Patched in the unit tests."""
    # pylint: disable=import-outside-toplevel
    from openbb_core.provider.utils.helpers import amake_request

    async def _callback(response, _session):
        try:
            body = await response.json(content_type=None)
        except Exception:  # noqa: BLE001  (non-JSON error page)
            body = {"error": await response.text()}
        return {"status": response.status, "body": body}

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    out = await amake_request(url, headers=headers, response_callback=_callback, **kwargs)
    return int(out["status"]), out["body"]  # type: ignore[index]


def _error_code(body: Any) -> str:
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            return str(err.get("code") or err.get("message") or "")
        return str(body.get("code") or err or "")
    return ""


async def fetch_sentiment(symbol: str, cycle: Cycle, **kwargs: Any) -> dict[str, Any]:
    """Fetch one ticker from a free route and return the ``data`` object.

    Raises
    ------
    NoCrowdDataError
        HTTP 404: no pro traders talked about this ticker.
    FreeLimitReachedError
        HTTP 429: the free limit (50 calls a day per IP) was reached.
    OpenBBError
        Any other non-200 answer.
    """
    sym = symbol.strip().upper()
    status, body = await get_json(build_url(sym, cycle), **kwargs)
    if status == 200 and isinstance(body, dict) and isinstance(body.get("data"), dict):
        data = dict(body["data"])
        data.setdefault("ticker", sym)
        data.setdefault("cycle", cycle)
        if "low_coverage" not in data and isinstance(body.get("low_coverage"), bool):
            data["low_coverage"] = body["low_coverage"]
        return data
    if status == 404:
        raise NoCrowdDataError(
            f"CrowdWisdom Trading has no {cycle} crowd sentiment for '{sym}'. "
            "Check the ticker (e.g. AAPL, SPY, BTC-USD, GC=F, ^SPX, EURUSD=X)."
        )
    if status == 429:
        raise FreeLimitReachedError(
            "CrowdWisdom Trading free limit reached (50 calls a day per IP). "
            f"Try again tomorrow or see {DOCS_URL}."
        )
    code = _error_code(body)
    raise OpenBBError(
        f"CrowdWisdom Trading request for '{sym}' failed: HTTP {status}"
        + (f" {code}" if code else "")
    )
