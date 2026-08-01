"""
BudgetGuard: read today's running cost, hard-block before the next LLM
call if the daily cap is exceeded. Same idea as the original design's
BudgetGuard-reads-agent_health_1m pattern, against a plain query instead
of a continuous aggregate (see cost_repository.py's docstring).
"""
from sqlalchemy.ext.asyncio import AsyncSession

from src.economics.cost_repository import total_cost_today


class BudgetExceededError(Exception):
    def __init__(self, spent: float, cap: float):
        self.spent = spent
        self.cap = cap
        super().__init__(f"daily budget exceeded: ${spent:.4f} spent against a ${cap:.4f} cap")


class BudgetGuard:
    def __init__(self, daily_cap_usd: float):
        self.daily_cap_usd = daily_cap_usd

    async def check(self, session: AsyncSession) -> None:
        spent = await total_cost_today(session)
        if spent >= self.daily_cap_usd:
            raise BudgetExceededError(spent, self.daily_cap_usd)
