import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import DisputeRequest, HITLReviewOut, ResolveRequest
from src.database.engine import get_session
from src.hitl.feedback import record_dispute
from src.hitl.queue import get_pending, resolve
from src.security.rbac import Role, require_role

router = APIRouter(prefix="/hitl", tags=["hitl"])


@router.get("/pending", response_model=list[HITLReviewOut])
async def list_pending(
    session: AsyncSession = Depends(get_session),
    _role=Depends(require_role(Role.REVIEWER)),
):
    return await get_pending(session)


@router.post("/{hitl_id}/resolve")
async def resolve_hitl(
    hitl_id: uuid.UUID, body: ResolveRequest,
    session: AsyncSession = Depends(get_session),
    _role=Depends(require_role(Role.REVIEWER)),
):
    try:
        await resolve(session, hitl_id, body.status)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "resolved"}


@router.post("/{review_id}/dispute")
async def dispute_finding(
    review_id: uuid.UUID, body: DisputeRequest,
    session: AsyncSession = Depends(get_session),
    _role=Depends(require_role(Role.VIEWER)),
):
    dispute_id = await record_dispute(session, body.finding_id, review_id, body.disputed_by, body.comment)
    return {"dispute_id": str(dispute_id)}
