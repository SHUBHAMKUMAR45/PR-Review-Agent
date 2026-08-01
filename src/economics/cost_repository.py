"""
Reads aggregated cost/latency data from agent_events. The original
design put this behind continuous aggregates (Tiger/TimescaleDB); those
aren't available here (ADR-007), so these are plain GROUP BY queries
against agent_events directly. Correct at this project's actual event
volume; a real continuous aggregate would matter once queries are
scanning millions of rows on every dashboard refresh, which is not
where this project is.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import AgentEvent


async def total_cost_since(session: AsyncSession, since: datetime) -> float:
    result = await session.execute(
        select(func.coalesce(func.sum(AgentEvent.cost_usd), 0)).where(AgentEvent.ts >= since)
    )
    return float(result.scalar_one())


async def total_cost_today(session: AsyncSession) -> float:
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return await total_cost_since(session, start_of_day)


async def cost_per_review(session: AsyncSession, review_id: uuid.UUID) -> float:
    result = await session.execute(
        select(func.coalesce(func.sum(AgentEvent.cost_usd), 0)).where(AgentEvent.review_id == review_id)
    )
    return float(result.scalar_one())


async def cost_by_agent_since(session: AsyncSession, since: datetime) -> dict[str, float]:
    result = await session.execute(
        select(AgentEvent.agent, func.coalesce(func.sum(AgentEvent.cost_usd), 0))
        .where(AgentEvent.ts >= since)
        .group_by(AgentEvent.agent)
    )
    return {agent: float(cost) for agent, cost in result.all()}
