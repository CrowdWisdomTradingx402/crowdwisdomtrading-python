"""Release check: no price in the live catalog is above what the package may pay. Reads the free price list only.

  CWT_LIVE_TESTS=1 python -m pytest tests/test_live_prices.py -q
"""
from __future__ import annotations

import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crowdwisdomtrading.payment import HIGHER_LIMITS, OWN_API  # noqa: E402

NORMAL_LIMIT = "$1"  # default of the x402 library


def too_expensive(routes):
    """Paths whose listed price is above the package limit."""
    def limit(path):
        return int(Decimal(HIGHER_LIMITS.get(path, NORMAL_LIMIT).lstrip("$")) * 1_000_000)

    return [r["path"] for r in routes if int(r["price_atomic_usdc"]) > limit(r["path"])]


def test_check_catches_a_price_above_the_limit():
    day, one = "/x402/setups/today", "/x402/consensus/{ticker}"
    ok = [{"path": day, "price_atomic_usdc": 10_000_000}, {"path": one, "price_atomic_usdc": 1_000_000}]
    assert too_expensive(ok) == []
    bad = [{"path": day, "price_atomic_usdc": 10_000_001}, {"path": one, "price_atomic_usdc": 1_000_001}]
    assert too_expensive(bad) == [day, one]


@pytest.mark.skipif(os.getenv("CWT_LIVE_TESTS") != "1", reason="set CWT_LIVE_TESTS=1 to read the live price list")
def test_live_prices_are_within_the_limits():
    routes = requests.get(f"{OWN_API}/x402/catalog", timeout=30).json()["routes"]
    assert len(routes) >= 5
    assert too_expensive(routes) == []
