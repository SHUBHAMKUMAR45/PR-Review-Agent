import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.contracts import Review
from src.database.models import AgentEvent, FindingRecord, PRReviewRecord
from src.observability import RunLog


async def save_review(
    session: AsyncSession, repo: str, pr_number: int, base_sha: str, head_sha: str, review: Review
) -> uuid.UUID:
    record = PRReviewRecord(
        repo=repo, pr_number=pr_number, base_sha=base_sha, head_sha=head_sha,
        overall_confidence=review.overall_confidence, has_critical=review.has_critical,
        action=review.action,
    )
    for f in review.findings:
        record.findings.append(FindingRecord(
            agent_type=f.agent_type.value, severity=f.severity.value, category=f.category,
            summary=f.summary, file_path=f.file_path, line_start=f.line_start,
            line_end=f.line_end, rationale=f.rationale, suggestion=f.suggestion,
            confidence=f.confidence,
        ))
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return record.id


async def get_review(session: AsyncSession, review_id: uuid.UUID) -> PRReviewRecord | None:
    result = await session.execute(
        select(PRReviewRecord).where(PRReviewRecord.id == review_id)
    )
    review = result.scalar_one_or_none()
    if review is not None:
        await session.refresh(review, attribute_names=["findings"])
    return review


async def save_events(session: AsyncSession, review_id: uuid.UUID, run_log: RunLog) -> None:
    for event in run_log.events:
        session.add(AgentEvent(
            review_id=review_id, agent=event["agent"], event_type="llm.call",
            model=event["model"], tokens_in=event["tokens_in"], tokens_out=event["tokens_out"],
            cost_usd=event["cost_usd"], latency_ms=event["latency_ms"],
        ))
    await session.commit()


async def get_events_for_review(session: AsyncSession, review_id: uuid.UUID) -> list[AgentEvent]:
    result = await session.execute(
        select(AgentEvent).where(AgentEvent.review_id == review_id).order_by(AgentEvent.ts)
    )
    return list(result.scalars().all())


async def list_recent_reviews(session: AsyncSession, limit: int = 20) -> list[PRReviewRecord]:
    from sqlalchemy.orm import selectinload
    result = await session.execute(
        select(PRReviewRecord)
        .options(selectinload(PRReviewRecord.findings))
        .order_by(PRReviewRecord.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
