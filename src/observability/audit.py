"""
The audit trail is the SAME agent_events table the trace viewer and cost
ledger read -- append-only by construction (nothing in this codebase
issues an UPDATE or DELETE against it). This module's only job is
querying it in the shape an auditor actually wants: everything that
happened for one review, in order, human-readable.
"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.database.repository import get_events_for_review


async def reconstruct_review_trail(session: AsyncSession, review_id: uuid.UUID) -> list[dict]:
    events = await get_events_for_review(session, review_id)
    return [
        {
            "ts": e.ts.isoformat(),
            "agent": e.agent,
            "event_type": e.event_type,
            "model": e.model,
            "cost_usd": float(e.cost_usd) if e.cost_usd is not None else None,
            "latency_ms": e.latency_ms,
            "outcome": e.outcome,
            "confidence": float(e.confidence) if e.confidence is not None else None,
        }
        for e in events
    ]
