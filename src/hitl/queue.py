"""
Human-in-the-loop approval queue.

Where this actually gets consulted is still an open question: ADR-004
(the MVP) routes low-confidence/CRITICAL reviews through GitHub's own
REQUEST_CHANGES state, not a custom queue with a UI. This module exists
because it's in the original module map and the DB tables exist;
nothing in main.py's production path writes to it yet. Building the
persistence layer doesn't resolve which HITL mechanism is authoritative
-- that's still ADR-004's call, restated here, not silently overridden.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import HITLReview


async def enqueue_for_review(session: AsyncSession, review_id: uuid.UUID, assigned_to: str | None = None) -> uuid.UUID:
    entry = HITLReview(review_id=review_id, status="pending", assigned_to=assigned_to)
    session.add(entry)
    await session.commit()
    await session.refresh(entry)
    return entry.id


async def get_pending(session: AsyncSession) -> list[HITLReview]:
    result = await session.execute(select(HITLReview).where(HITLReview.status == "pending"))
    return list(result.scalars().all())


async def resolve(session: AsyncSession, hitl_id: uuid.UUID, status: str) -> None:
    if status not in ("approved", "rejected"):
        raise ValueError(f"invalid resolution status: {status!r}")
    entry = await session.get(HITLReview, hitl_id)
    if entry is None:
        raise ValueError(f"no HITL review found for id {hitl_id}")
    entry.status = status
    entry.resolved_at = datetime.now(timezone.utc)
    await session.commit()
