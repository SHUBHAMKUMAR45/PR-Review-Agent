from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import CostSummaryOut
from src.database.engine import get_session
from src.economics.cost_repository import cost_by_agent_since, total_cost_today
from src.security.rbac import Role, require_role

router = APIRouter(prefix="/economics", tags=["economics"])


@router.get("/today", response_model=CostSummaryOut)
async def cost_today(
    session: AsyncSession = Depends(get_session),
    _role=Depends(require_role(Role.VIEWER)),
):
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    total = await total_cost_today(session)
    by_agent = await cost_by_agent_since(session, start_of_day)
    return CostSummaryOut(total_cost_usd=total, by_agent=by_agent)
