import uuid

import pytest

from src.contracts import AgentType, Finding, Review, Severity
from src.database.repository import save_review
from src.hitl.escalation import escalate
from src.hitl.feedback import get_disputes_for_review, record_dispute
from src.hitl.queue import enqueue_for_review, get_pending, resolve


def _finding():
    return Finding(agent_type=AgentType.SECURITY, severity=Severity.CRITICAL, category="x",
                    summary="x", file_path="a.py", line_start=1, line_end=1, rationale="x", confidence=0.4)


@pytest.mark.asyncio
async def test_enqueue_and_get_pending_round_trip(db_session):
    review = Review(findings=[_finding()], overall_confidence=0.4, has_critical=True, action="request_changes")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    await enqueue_for_review(db_session, review_id)

    pending = await get_pending(db_session)
    assert len(pending) == 1
    assert pending[0].review_id == review_id
    assert pending[0].status == "pending"


@pytest.mark.asyncio
async def test_resolve_removes_entry_from_pending(db_session):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)
    hitl_id = await enqueue_for_review(db_session, review_id)

    await resolve(db_session, hitl_id, "approved")

    pending = await get_pending(db_session)
    assert pending == []


@pytest.mark.asyncio
async def test_resolve_rejects_invalid_status(db_session):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)
    hitl_id = await enqueue_for_review(db_session, review_id)

    with pytest.raises(ValueError):
        await resolve(db_session, hitl_id, "maybe")


@pytest.mark.asyncio
async def test_escalate_assigns_to_a_specific_person(db_session):
    review = Review(findings=[_finding()], overall_confidence=0.4, has_critical=True, action="request_changes")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    await escalate(db_session, review_id, assigned_to="shubham")

    pending = await get_pending(db_session)
    assert pending[0].assigned_to == "shubham"


@pytest.mark.asyncio
async def test_record_and_retrieve_dispute(db_session):
    review = Review(findings=[_finding()], overall_confidence=0.4, has_critical=True, action="request_changes")
    review_id = await save_review(db_session, "acme/repo", 1, "b", "h", review)

    from src.database.repository import get_review
    fetched = await get_review(db_session, review_id)
    finding_id = fetched.findings[0].id

    await record_dispute(db_session, finding_id, review_id, disputed_by="dev@example.com", comment="not actually reachable")

    disputes = await get_disputes_for_review(db_session, review_id)
    assert len(disputes) == 1
    assert disputes[0].disputed_by == "dev@example.com"
