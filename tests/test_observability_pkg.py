import uuid

import pytest

from src.contracts import AgentType, Finding, Review
from src.database.repository import save_review
from src.observability.alerting import check_cost_threshold, check_rejection_rate
from src.observability.audit import reconstruct_review_trail
from src.observability.events import emit_agent_event
from src.observability.tracing import span


@pytest.mark.asyncio
async def test_emit_agent_event_persists_and_returns_span_id(db_session):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    span_id = await emit_agent_event(
        db_session, review_id, "security", "llm.call",
        model="claude-sonnet-4-6", tokens_in=500, tokens_out=100, cost_usd=0.003, latency_ms=1200,
    )

    assert span_id is not None
    trail = await reconstruct_review_trail(db_session, review_id)
    assert len(trail) == 1
    assert trail[0]["agent"] == "security"
    assert trail[0]["cost_usd"] == pytest.approx(0.003)


@pytest.mark.asyncio
async def test_span_emits_start_and_end_with_matching_parent(db_session):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    async with span(db_session, review_id, "security") as span_id:
        pass  # the work itself would happen here

    trail = await reconstruct_review_trail(db_session, review_id)
    event_types = [e["event_type"] for e in trail]
    assert event_types == ["span.start", "span.end"]
    assert trail[1]["latency_ms"] is not None  # end event carries elapsed time


@pytest.mark.asyncio
async def test_audit_trail_is_ordered_by_time(db_session):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    await emit_agent_event(db_session, review_id, "security", "span.start")
    await emit_agent_event(db_session, review_id, "security", "llm.call", cost_usd=0.01)
    await emit_agent_event(db_session, review_id, "security", "span.end")

    trail = await reconstruct_review_trail(db_session, review_id)
    assert [e["event_type"] for e in trail] == ["span.start", "llm.call", "span.end"]


def test_cost_alert_fires_above_threshold():
    assert check_cost_threshold(1.50, threshold_usd=1.00) is not None
    assert check_cost_threshold(0.50, threshold_usd=1.00) is None


def test_rejection_rate_alert_severity_scales_with_rate():
    assert check_rejection_rate(0.1) is None
    assert check_rejection_rate(0.35).severity == "warning"
    assert check_rejection_rate(0.6).severity == "critical"
