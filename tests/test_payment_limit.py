"""setups_today() costs $10.00: the x402 client's $1 limit is raised for that one call only. No network, no money."""
from __future__ import annotations

import base64
import io
import json
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("x402")

from crowdwisdomtrading.payment import BASE_MAINNET, OWN_API, PaymentFailed, payment_session  # noqa: E402

KEY = "0x" + "11" * 32
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
DAY = "/x402/setups/today"


def _unpaid(request, usd=10):
    """The 402 answer of a fake server that asks `usd`."""
    need = {"x402Version": 2, "resource": {"url": request.url}, "accepts": [{
        "scheme": "exact", "network": BASE_MAINNET, "asset": USDC, "amount": str(int(usd * 1_000_000)),
        "payTo": "0x" + "22" * 20, "maxTimeoutSeconds": 60, "extra": {"name": "USD Coin", "version": "2"}}]}
    response = _answer(request, 402)
    response.headers["PAYMENT-REQUIRED"] = base64.b64encode(json.dumps(need).encode()).decode()
    return response


def _answer(request, status):
    response = requests.Response()
    response.request, response.url, response.status_code = request, request.url, status
    response._content, response.raw = b"{}", io.BytesIO(b"{}")
    return response


def _pay(monkeypatch, base, path, usd):
    """Status of a call to a fake server that asks `usd` first and answers 200 to a signed payment."""
    def fake_send(self, request, **kwargs):
        signed = any(h.lower() == "payment-signature" for h in request.headers)
        return _answer(request, 200) if signed else _unpaid(request, usd)

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", fake_send)
    return payment_session(KEY, base_url=base).get(base + path).status_code


@pytest.mark.parametrize("path,usd", [(DAY, 10), (DAY + "?cycle=daily", 10), ("/x402/setups/latest/NVDA", 0.5)])
def test_our_prices_are_paid(monkeypatch, path, usd):
    assert _pay(monkeypatch, OWN_API, path, usd) == 200


@pytest.mark.parametrize("base,path,usd", [
    (OWN_API, DAY, 10.01),                       # never more than the listed price
    (OWN_API, "/x402/setups/latest/NVDA", 10),   # every other call keeps the $1 limit
    ("https://api.test.local", DAY, 10),         # another server never gets the higher limit
])
def test_anything_else_is_refused(monkeypatch, base, path, usd):
    with pytest.raises(PaymentFailed, match="spend_controls"):
        _pay(monkeypatch, base, path, usd)


def test_broken_connection_after_payment_says_maybe_charged(monkeypatch):
    """The server takes the money before it answers, so a timeout there must not read as 'not paid'."""
    signed_calls = []

    def fake_send(self, request, **kwargs):
        if any(h.lower() == "payment-signature" for h in request.headers):
            signed_calls.append(request.url)
            raise requests.ReadTimeout("read timed out")
        return _unpaid(request)

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", fake_send)
    with pytest.raises(PaymentFailed, match="may have been charged"):
        payment_session(KEY, base_url=OWN_API).get(OWN_API + DAY)
    assert len(signed_calls) == 1  # never paid twice by itself


def test_broken_connection_before_payment_does_not_say_charged(monkeypatch):
    def fake_send(self, request, **kwargs):
        raise requests.ReadTimeout("read timed out")

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", fake_send)
    with pytest.raises(PaymentFailed) as err:
        payment_session(KEY, base_url=OWN_API).get(OWN_API + DAY)
    assert "charged" not in str(err.value)
