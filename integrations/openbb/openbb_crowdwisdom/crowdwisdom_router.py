"""CrowdWisdom Trading router: ``obb.crowdwisdom.daily`` and ``obb.crowdwisdom.weekly``."""

from openbb_core.app.model.command_context import CommandContext
from openbb_core.app.model.example import APIEx
from openbb_core.app.model.obbject import OBBject
from openbb_core.app.provider_interface import (
    ExtraParams,
    ProviderChoices,
    StandardParams,
)
from openbb_core.app.query import Query
from openbb_core.app.router import Router

router = Router(
    prefix="",
    description="Crowd sentiment from CrowdWisdom Trading (free, no API key).",
)


@router.command(
    model="CrowdWisdomDailySentiment",
    examples=[
        APIEx(parameters={"symbol": "AAPL", "provider": "crowdwisdom"}),
        APIEx(
            description="Several symbols: one free call each.",
            parameters={"symbol": "SPY,BTC-USD,GC=F", "provider": "crowdwisdom"},
        ),
    ],
    widget_config={
        "name": "Crowd Sentiment (Daily)",
        "description": "Latest daily crowd sentiment score from CrowdWisdom Trading.",
        "category": "Sentiment",
        "subCategory": "CrowdWisdom Trading",
        "refetchInterval": False,
    },
)
async def daily(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Latest daily crowd sentiment (-100 to +100) and number of pro traders per ticker."""
    return await OBBject.from_query(Query(**locals()))


@router.command(
    model="CrowdWisdomWeeklySentiment",
    examples=[
        APIEx(parameters={"symbol": "AAPL", "provider": "crowdwisdom"}),
        APIEx(parameters={"symbol": "^SPX", "provider": "crowdwisdom"}),
    ],
    widget_config={
        "name": "Crowd Sentiment (Weekly)",
        "description": "Latest weekly crowd sentiment score from CrowdWisdom Trading.",
        "category": "Sentiment",
        "subCategory": "CrowdWisdom Trading",
        "refetchInterval": False,
    },
)
async def weekly(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Latest weekly crowd sentiment (-100 to +100) and number of pro traders per ticker."""
    return await OBBject.from_query(Query(**locals()))
