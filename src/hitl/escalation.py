"""Escalation is just enqueue_for_review with an explicit assignee and a
distinct-enough call site to be greppable -- deliberately not a
separate mechanism from the queue. A second queue for "the urgent
queue" is how the human-bottleneck failure mode (L8) gets worse, not
better: one queue, prioritized by querying for has_critical, not two
queues that can silently disagree about what's pending."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.hitl.queue import enqueue_for_review


async def escalate(session: AsyncSession, review_id: uuid.UUID, assigned_to: str) -> uuid.UUID:
    return await enqueue_for_review(session, review_id, assigned_to=assigned_to)
