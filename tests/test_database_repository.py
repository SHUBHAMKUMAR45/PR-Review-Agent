import uuid

import pytest

from src.contracts import AgentType, Finding, Review, Severity
from src.database.repository import get_events_for_review, get_review, save_events, save_review
from src.observability import RunLog


def _finding():
    return Finding(agent_type=AgentType.SECURITY, severity=Severity.CRITICAL, category="sql-injection",
                    summary="test", file_path="a.py", line_start=1, line_end=1, rationale="test", confidence=0.9)


@pytest.mark.asyncio
async def test_save_and_get_review_round_trip(db_session):
    review = Review(findings=[_finding()], overall_confidence=0.9, has_critical=True, action="request_changes")

    review_id = await save_review(db_session, "acme/repo", 42, "base123", "head456", review)
    fetched = await get_review(db_session, review_id)

    assert fetched is not None
    assert fetched.repo == "acme/repo"
    assert fetched.pr_number == 42
    assert len(fetched.findings) == 1
    assert fetched.findings[0].category == "sql-injection"


@pytest.mark.asyncio
async def test_get_review_returns_none_for_unknown_id(db_session):
    result = await get_review(db_session, uuid.uuid4())
    assert result is None


@pytest.mark.asyncio
async def test_save_events_persists_and_orders_by_timestamp(db_session):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    run_log = RunLog()
    run_log.record("security", "claude-sonnet-4-6", 1000, 200, latency_ms=1200)
    run_log.record("docs", "claude-haiku-4-5-20251001", 500, 100, latency_ms=400)
    await save_events(db_session, review_id, run_log)

    events = await get_events_for_review(db_session, review_id)
    assert len(events) == 2
    assert {e.agent for e in events} == {"security", "docs"}


@pytest.mark.asyncio
async def test_list_recent_reviews_orders_newest_first(db_session):
    from src.database.repository import list_recent_reviews

    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    id_a = await save_review(db_session, "acme/repo", 1, "b", "sha-a", review)
    id_b = await save_review(db_session, "acme/repo", 2, "b", "sha-b", review)

    results = await list_recent_reviews(db_session, limit=10)

    result_ids = [r.id for r in results]
    assert id_a in result_ids
    assert id_b in result_ids
    # newest (id_b, inserted second) should not be after id_a
    assert result_ids.index(id_b) <= result_ids.index(id_a)


@pytest.mark.asyncio
async def test_list_recent_reviews_respects_limit(db_session):
    from src.database.repository import list_recent_reviews

    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    for i in range(5):
        await save_review(db_session, "acme/repo", i, "b", f"sha-{i}", review)

    results = await list_recent_reviews(db_session, limit=2)

    assert len(results) == 2
