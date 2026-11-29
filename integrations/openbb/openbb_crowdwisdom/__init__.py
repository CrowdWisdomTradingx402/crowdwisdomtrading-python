"""CrowdWisdom Trading provider extension for the OpenBB Platform."""

from openbb_core.provider.abstract.provider import Provider

from openbb_crowdwisdom.models.crowd_sentiment import (
    CrowdWisdomDailySentimentFetcher,
    CrowdWisdomWeeklySentimentFetcher,
)

__version__ = "0.1.0"

crowdwisdom_provider = Provider(
    name="crowdwisdom",
    website="https://www.crowdwisdomtrading.com/x402",
    description="""CrowdWisdom Trading: the crowd's daily and weekly sentiment for one ticker,
    as a single score (-100 = everyone short, +100 = everyone long) from pro traders on YouTube,
    X, StockTwits, Reddit, broker platforms, podcasts and newsletters. Covers US stocks, ETFs,
    crypto, futures, indices and FX. Free, no API key, 50 calls a day per IP.
    Aggregated crowd opinion for research only, not investment advice.
    Data terms: https://www.crowdwisdomtrading.com/api-terms""",
    credentials=[],
    fetcher_dict={
        "CrowdWisdomDailySentiment": CrowdWisdomDailySentimentFetcher,
        "CrowdWisdomWeeklySentiment": CrowdWisdomWeeklySentimentFetcher,
    },
    repr_name="CrowdWisdom Trading",
    instructions="No credentials needed. The free routes allow 50 calls a day per IP address.",
)
