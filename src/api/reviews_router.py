import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import ReviewOut
from src.database.engine import get_session
from src.database.repository import get_review, list_recent_reviews

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("", response_model=list[ReviewOut])
async def list_reviews(limit: int = 20, session: AsyncSession = Depends(get_session)):
    return await list_recent_reviews(session, limit=limit)


@router.get("/{review_id}", response_model=ReviewOut)
async def get_review_by_id(review_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    review = await get_review(session, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="review not found")
    return review
