"""
Dispute/feedback capture -- recording only, NOT wired to change future
behavior. That's deliberate: the L8 failure-mode catalog names
feedback-loop poisoning as a real risk (a few noisy disputes silently
retraining a prompt). A minimum-evidence threshold before acting on
feedback is explicitly deferred in docs/testing-and-hitl.md; this
module doesn't quietly build that missing piece, it just stores what
was disputed and by whom, for a human to look at.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import HITLFeedback


async def record_dispute(
    session: AsyncSession, finding_id: uuid.UUID, review_id: uuid.UUID, disputed_by: str, comment: str | None = None,
) -> uuid.UUID:
    entry = HITLFeedback(finding_id=finding_id, review_id=review_id, disputed_by=disputed_by, comment=comment)
    session.add(entry)
    await session.commit()
    await session.refresh(entry)
    return entry.id


async def get_disputes_for_review(session: AsyncSession, review_id: uuid.UUID) -> list[HITLFeedback]:
    result = await session.execute(select(HITLFeedback).where(HITLFeedback.review_id == review_id))
    return list(result.scalars().all())
