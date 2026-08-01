"""
Span tracking: a context manager that emits span.start / span.end events
around a block of work, threading parent_span so a trace viewer can
reconstruct nesting (e.g. review -> security agent -> llm.call).
"""
import time
import uuid
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from src.observability.events import emit_agent_event


@asynccontextmanager
async def span(session: AsyncSession, review_id: uuid.UUID, agent: str, parent_span: uuid.UUID | None = None):
    start = time.monotonic()
    span_id = await emit_agent_event(session, review_id, agent, "span.start", parent_span=parent_span)
    try:
        yield span_id
    finally:
        latency_ms = int((time.monotonic() - start) * 1000)
        await emit_agent_event(
            session, review_id, agent, "span.end", latency_ms=latency_ms, parent_span=parent_span,
        )
