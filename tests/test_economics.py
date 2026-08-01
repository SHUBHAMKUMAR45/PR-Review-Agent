import datetime

import pytest

from src.contracts import Review
from src.database.repository import save_review
from src.economics.budget import BudgetExceededError, BudgetGuard
from src.economics.cost_repository import cost_by_agent_since, cost_per_review, total_cost_today
from src.economics.routing_advisor import advise
from src.observability.events import emit_agent_event


async def _make_review(session, head_sha="h"):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    return await save_review(session, "acme/repo", 1, "b", head_sha, review)


@pytest.mark.asyncio
async def test_cost_per_review_sums_only_that_reviews_events(db_session):
    review_a = await _make_review(db_session, head_sha="head-a")
    review_b = await _make_review(db_session, head_sha="head-b")
    await emit_agent_event(db_session, review_a, "security", "llm.call", cost_usd=0.01)
    await emit_agent_event(db_session, review_a, "quality", "llm.call", cost_usd=0.02)
    await emit_agent_event(db_session, review_b, "security", "llm.call", cost_usd=0.99)

    assert await cost_per_review(db_session, review_a) == pytest.approx(0.03)
    assert await cost_per_review(db_session, review_b) == pytest.approx(0.99)


@pytest.mark.asyncio
async def test_cost_by_agent_groups_correctly(db_session):
    review_id = await _make_review(db_session)
    await emit_agent_event(db_session, review_id, "security", "llm.call", cost_usd=0.01)
    await emit_agent_event(db_session, review_id, "security", "llm.call", cost_usd=0.01)
    await emit_agent_event(db_session, review_id, "docs", "llm.call", cost_usd=0.005)

    by_agent = await cost_by_agent_since(db_session, since=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc))
    assert by_agent["security"] == pytest.approx(0.02)
    assert by_agent["docs"] == pytest.approx(0.005)


@pytest.mark.asyncio
async def test_budget_guard_blocks_once_cap_exceeded(db_session):
    review_id = await _make_review(db_session)
    await emit_agent_event(db_session, review_id, "security", "llm.call", cost_usd=5.00)

    guard = BudgetGuard(daily_cap_usd=1.00)
    with pytest.raises(BudgetExceededError):
        await guard.check(db_session)


@pytest.mark.asyncio
async def test_budget_guard_allows_under_cap(db_session):
    review_id = await _make_review(db_session)
    await emit_agent_event(db_session, review_id, "security", "llm.call", cost_usd=0.10)

    guard = BudgetGuard(daily_cap_usd=1.00)
    await guard.check(db_session)  # should not raise


def test_routing_advisor_leaves_docs_alone_already_on_haiku():
    advice = advise("docs", 0.95, current_model="claude-haiku-4-5-20251001")
    assert advice.suggested_model == "claude-haiku-4-5-20251001"
    assert advice.reason == "no change suggested"


def test_routing_advisor_flags_security_for_ab_test_at_high_confidence():
    advice = advise("security", 0.95, current_model="claude-sonnet-4-6")
    assert advice.suggested_model == "claude-haiku-4-5-20251001"
    assert "A/B" in advice.reason


def test_routing_advisor_no_change_at_moderate_confidence():
    advice = advise("security", 0.7, current_model="claude-sonnet-4-6")
    assert advice.suggested_model == "claude-sonnet-4-6"
