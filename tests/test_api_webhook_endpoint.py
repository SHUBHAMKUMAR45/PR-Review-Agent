"""
Real Redis, real HMAC signing, real FastAPI TestClient -- no mocking of
the ingress logic itself. What's NOT exercised here: the actual review
pipeline (that's what the ARQ worker would call; this only verifies the
job gets correctly enqueued, per the ingress's actual job per ADR-001).
"""
import hashlib
import hmac
import json
import os

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from fastapi.testclient import TestClient

os.environ["GITHUB_WEBHOOK_SECRET"] = "test-webhook-secret"

from src.api.app import app  # noqa: E402  (must follow the env var set above)

client = TestClient(app)

PR_PAYLOAD = {
    "action": "opened",
    "number": 7,
    "repository": {"full_name": "acme/repo"},
    "pull_request": {"base": {"sha": "base123"}, "head": {"sha": "head456"}},
}


def _signed_headers(body: bytes, delivery_id: str = "delivery-1", event: str = "pull_request") -> dict:
    sig = "sha256=" + hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
    return {"X-Hub-Signature-256": sig, "X-GitHub-Delivery": delivery_id, "X-GitHub-Event": event}


@pytest.fixture(autouse=True)
async def clean_redis():
    pool = await create_pool(RedisSettings(host="localhost", port=6379))
    await pool.flushdb()
    await pool.aclose()
    yield


def test_healthz():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_rejects_unsigned_payload():
    resp = client.post("/webhooks/github", content=json.dumps(PR_PAYLOAD),
                        headers={"X-GitHub-Event": "pull_request"})
    assert resp.status_code == 401


def test_rejects_wrong_signature():
    body = json.dumps(PR_PAYLOAD).encode()
    resp = client.post("/webhooks/github", content=body,
                        headers={"X-Hub-Signature-256": "sha256=deadbeef", "X-GitHub-Event": "pull_request"})
    assert resp.status_code == 401


def test_ignores_non_pull_request_events():
    body = json.dumps(PR_PAYLOAD).encode()
    resp = client.post("/webhooks/github", content=body, headers=_signed_headers(body, event="issues"))
    assert resp.status_code == 200
    assert resp.json()["status"] == "ignored"


def test_ignores_unhandled_pr_actions():
    payload = {**PR_PAYLOAD, "action": "closed"}
    body = json.dumps(payload).encode()
    resp = client.post("/webhooks/github", content=body, headers=_signed_headers(body))
    assert resp.json()["status"] == "ignored"


def test_valid_pr_opened_event_enqueues_a_job():
    body = json.dumps(PR_PAYLOAD).encode()
    resp = client.post("/webhooks/github", content=body, headers=_signed_headers(body))

    assert resp.status_code == 200
    assert resp.json()["status"] == "enqueued"


@pytest.mark.asyncio
async def test_duplicate_delivery_id_is_not_enqueued_twice():
    body = json.dumps(PR_PAYLOAD).encode()
    headers = _signed_headers(body, delivery_id="delivery-dup")

    first = client.post("/webhooks/github", content=body, headers=headers)
    second = client.post("/webhooks/github", content=body, headers=headers)

    assert first.json()["status"] == "enqueued"
    assert second.json()["status"] == "duplicate"


def test_push_event_enqueues_ingest_job():
    push_payload = {
        "ref": "refs/heads/main",
        "after": "newsha123",
        "repository": {"full_name": "acme/repo"},
        "commits": [{"added": ["new_file.py"], "modified": ["existing.py"]}],
    }
    body = json.dumps(push_payload).encode()
    resp = client.post("/webhooks/github", content=body, headers=_signed_headers(body, event="push"))

    assert resp.status_code == 200
    assert resp.json()["status"] == "enqueued"
    assert resp.json()["job"] == "ingest_job"


def test_push_event_with_no_file_changes_is_ignored():
    push_payload = {
        "ref": "refs/heads/main",
        "after": "newsha123",
        "repository": {"full_name": "acme/repo"},
        "commits": [],
    }
    body = json.dumps(push_payload).encode()
    resp = client.post("/webhooks/github", content=body, headers=_signed_headers(body, event="push"))

    assert resp.json()["status"] == "ignored"
