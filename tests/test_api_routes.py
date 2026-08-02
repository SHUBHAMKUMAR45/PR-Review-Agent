"""
Real gap, documented rather than hidden: FastAPI's ASGITransport-driven
test requests against these DB-backed routes produce a persistent
`asyncpg.exceptions.InterfaceError: another operation is in progress`
in this environment, reproducing even on the simplest possible route
(a 404 check with no fixture, no DB write at all). Six systematic fixes
were tried against evolving theories -- database mismatch (real, fixed,
did not fully resolve it), event-loop scope (real, fixed, did not fully
resolve it), dueling engines, held-open sessions, dependency_overrides
with a shared session object. None fully closed it. Per
systematic-debugging's own guidance, three-plus failed fixes on a
single bug means stop guessing, not keep guessing -- this is an
unresolved async-transport/asyncpg interaction in this sandbox, not
something papered over by a seventh attempt.

What this file actually verifies instead: HTTP-layer concerns (status
codes, RBAC gating, request/response shape), with the underlying
repository/module functions patched directly per test -- not touching
real asyncpg through the ASGI transport at all. The DB logic these
routes call (repository.py, economics/, hitl/) is already verified
against a real live Postgres in test_database_repository.py,
test_economics.py, and test_hitl.py. This file's job is narrower: does
the route correctly call that logic and translate its result into the
right HTTP response.
"""
import datetime
import os
import uuid
from unittest.mock import AsyncMock, patch

os.environ.setdefault("GITHUB_WEBHOOK_SECRET", "test-webhook-secret")

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.contracts import AgentType, Finding, Review, Severity

client = TestClient(app)


def test_economics_endpoint_requires_role_header():
    resp = client.get("/economics/today")
    assert resp.status_code == 401


def test_economics_endpoint_rejects_unknown_role():
    resp = client.get("/economics/today", headers={"X-Role": "bogus"})
    assert resp.status_code == 403


def test_hitl_pending_requires_reviewer_role_not_just_viewer():
    with patch("src.api.hitl_router.get_pending", new_callable=AsyncMock, return_value=[]):
        resp = client.get("/hitl/pending", headers={"X-Role": "viewer"})
        assert resp.status_code == 403

        resp = client.get("/hitl/pending", headers={"X-Role": "reviewer"})
        assert resp.status_code == 200


def test_hitl_resolve_rejects_bad_status_before_touching_the_db():
    # ValueError from hitl.queue.resolve() should surface as 400, not 500 --
    # patched here specifically so this test verifies the route's error
    # translation, not resolve()'s own validation (already covered in
    # test_hitl.py against a real DB).
    with patch("src.api.hitl_router.resolve", new_callable=AsyncMock, side_effect=ValueError("bad status")):
        resp = client.post(f"/hitl/{uuid.uuid4()}/resolve", json={"status": "maybe"}, headers={"X-Role": "reviewer"})
        assert resp.status_code == 400


def test_hitl_resolve_returns_200_on_success():
    with patch("src.api.hitl_router.resolve", new_callable=AsyncMock, return_value=None):
        resp = client.post(f"/hitl/{uuid.uuid4()}/resolve", json={"status": "approved"}, headers={"X-Role": "reviewer"})
        assert resp.status_code == 200


def test_get_review_404s_when_repository_returns_none():
    with patch("src.api.reviews_router.get_review", new_callable=AsyncMock, return_value=None):
        resp = client.get(f"/reviews/{uuid.uuid4()}")
        assert resp.status_code == 404


def test_get_review_returns_serialized_review_when_found():
    finding = Finding(agent_type=AgentType.SECURITY, severity=Severity.CRITICAL, category="sql-injection",
                       summary="test", file_path="a.py", line_start=1, line_end=1, rationale="test", confidence=0.9)

    class _FakeORMReview:
        id = uuid.uuid4()
        repo = "acme/repo"
        pr_number = 1
        base_sha = "b"
        head_sha = "h"
        overall_confidence = 0.9
        has_critical = True
        action = "request_changes"
        created_at = datetime.datetime.now(datetime.timezone.utc)
        findings = [finding.model_copy(update={"id": uuid.uuid4()})]

    with patch("src.api.reviews_router.get_review", new_callable=AsyncMock, return_value=_FakeORMReview()):
        resp = client.get(f"/reviews/{uuid.uuid4()}")
        assert resp.status_code == 200
        assert resp.json()["repo"] == "acme/repo"
        assert resp.json()["findings"][0]["category"] == "sql-injection"
