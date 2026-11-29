# openbb-crowdwisdom

[OpenBB Platform](https://github.com/OpenBB-finance/OpenBB) extension for
[CrowdWisdom Trading](https://www.crowdwisdomtrading.com/x402): the crowd's daily and weekly sentiment for a
ticker, as one score from pro traders on YouTube, X, StockTwits, Reddit, broker platforms, podcasts and
newsletters.

- **Free, no API key.** 50 calls a day per IP address (per route).
- **Covers** US stocks, ETFs, crypto (`BTC-USD`), futures (`GC=F`), indices (`^SPX`) and FX (`EURUSD=X`).
- **Returns** `crowd_sentiment_score` from -100 (everyone short) to +100 (everyone long), `pro_traders`
  (distinct pro traders behind it), the session `date` and a `low_coverage` flag (fewer than 10 traders).

The data is aggregated crowd opinion for research only. It is not investment advice.

## Installation

```bash
pip install openbb-crowdwisdom
```

Until the PyPI release is out, install from GitHub:

```bash
pip install "openbb-crowdwisdom @ git+https://github.com/CrowdWisdomTradingx402/crowdwisdomtrading-python#subdirectory=integrations/openbb"
```

Works with `openbb-core>=2.0` (the `openbb` package rebuilds itself on the next `from openbb import obb`; run
`openbb-build` if it does not).

## Commands

| Command | Model | Route |
|---|---|---|
| `obb.crowdwisdom.daily(symbol)` | `CrowdWisdomDailySentiment` | `GET /x402/daily/{ticker}` |
| `obb.crowdwisdom.weekly(symbol)` | `CrowdWisdomWeeklySentiment` | `GET /x402/weekly/{ticker}` |

`symbol` takes one ticker or up to 10 comma-separated tickers. Each ticker is one call against the free limit.

## Usage

```python
from openbb import obb

obb.crowdwisdom.daily(symbol="AAPL").to_df()
obb.crowdwisdom.weekly(symbol="SPY,BTC-USD,GC=F").to_df()
```

| symbol | cycle | date | crowd_sentiment_score | pro_traders | low_coverage |
|---|---|---|---|---|---|
| AAPL | daily | 2026-11-27 | 42.5 | 158 | False |

The same commands are served by the OpenBB REST API (`openbb-api`) as
`GET /api/v1/crowdwisdom/daily?symbol=AAPL` and `/api/v1/crowdwisdom/weekly?symbol=AAPL`, and show up as
widgets ("Crowd Sentiment (Daily / Weekly)") when that API is added to OpenBB Workspace as a backend.

### Errors

| Case | Result |
|---|---|
| No traders talked about the ticker (HTTP 404 `NO_DATA`) | `EmptyDataError`; with several tickers, that ticker is skipped with a warning |
| Free limit reached (HTTP 429 `FREE_LIMIT_REACHED`) | `OpenBBError`: "free limit reached (50 calls a day per IP)" |

The extension never sends an API key and never pays.

## Development

```bash
pip install -e ".[test]"
pytest                          # offline, mocked HTTP (the live test is skipped)
pytest -m live tests/integration  # live: 2 calls to the free API (AAPL daily + weekly)
```

## Links

- Docs: https://www.crowdwisdomtrading.com/x402
- Data terms (own use only): https://www.crowdwisdomtrading.com/api-terms
- Source: https://github.com/CrowdWisdomTradingx402/crowdwisdomtrading-python/tree/main/integrations/openbb

## License

MIT for the code. The data returned by the API is covered by the
[CrowdWisdom Trading API terms](https://www.crowdwisdomtrading.com/api-terms).
