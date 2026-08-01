"""
Persistent event emission -- writes to the real agent_events table
(database/repository.py), unlike RunLog (observability/__init__.py)
which is in-memory only, scoped to a single run.

Both exist on purpose: RunLog is what a single stateless GitHub Action
run has always used (cheap, no DB round trip needed just to compute a
cost footer for one PR comment). emit_agent_event is for anything that
wants the event to survive past that one process -- the audit trail,
the trace viewer, cost rollups across many PRs. Nothing currently calls
this from the production path (main.py still only uses RunLog) --
wiring that in is a deliberate choice about whether persistent
observability is worth a DB round trip per LLM call, not done here.
"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import AgentEvent


async def emit_agent_event(
    session: AsyncSession, review_id: uuid.UUID, agent: str, event_type: str,
    model: str | None = None, tokens_in: int | None = None, tokens_out: int | None = None,
    cost_usd: float | None = None, latency_ms: int | None = None,
    outcome: str | None = None, confidence: float | None = None,
    payload: dict | None = None, parent_span: uuid.UUID | None = None,
) -> uuid.UUID:
    event = AgentEvent(
        review_id=review_id, agent=agent, event_type=event_type, model=model,
        tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost_usd, latency_ms=latency_ms,
        outcome=outcome, confidence=confidence, payload=payload, parent_span=parent_span,
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return event.span_id
