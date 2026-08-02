"""
FastAPI ingress: verify, dedupe, enqueue -- never handle a review inline.
Mirrors the original design's Part 3.1: acknowledge fast (200), let an
ARQ worker do the actual (slow, LLM-calling) work.
"""
import os

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI, Header, HTTPException, Request

from src.reliability.idempotency import IdempotencyStore
from src.webhook_receiver.parser import PullRequestWebhookPayload, PushWebhookPayload
from src.webhook_receiver.validator import verify_signature

app = FastAPI(title="PR Review Agent Ingress")

from src.api.economics_router import router as _economics_router  # noqa: E402
from src.api.hitl_router import router as _hitl_router  # noqa: E402
from src.api.reviews_router import router as _reviews_router  # noqa: E402

app.include_router(_reviews_router)
app.include_router(_economics_router)
app.include_router(_hitl_router)

_redis_settings = RedisSettings(
    host=os.environ.get("REDIS_HOST", "localhost"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
)


def _webhook_secret() -> str:
    # Read at call time, not import time -- tests set this via
    # monkeypatch/env after the module is already imported.
    return os.environ.get("GITHUB_WEBHOOK_SECRET", "")


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.post("/webhooks/github")
async def github_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
    x_github_delivery: str | None = Header(default=None),
    x_github_event: str | None = Header(default=None),
):
    body = await request.body()

    if not verify_signature(body, x_hub_signature_256, _webhook_secret()):
        raise HTTPException(status_code=401, detail="invalid signature")

    if x_github_event == "push":
        return await _handle_push(body, x_github_delivery)

    if x_github_event != "pull_request":
        return {"status": "ignored", "reason": f"event type {x_github_event!r} not handled"}

    payload = await request.json()
    if payload.get("action") not in ("opened", "synchronize"):
        return {"status": "ignored", "reason": f"action {payload.get('action')!r} not handled"}

    pool = await create_pool(_redis_settings)
    try:
        idempotency = IdempotencyStore(pool)
        if x_github_delivery and await idempotency.seen_before(x_github_delivery):
            return {"status": "duplicate", "delivery_id": x_github_delivery}

        pr_data = PullRequestWebhookPayload.from_github_payload(payload)
        await pool.enqueue_job(
            "review_job",
            repo=pr_data.repository_full_name, pr_number=pr_data.number,
            base_sha=pr_data.base_sha, head_sha=pr_data.head_sha,
        )
    finally:
        await pool.aclose()

    return {"status": "enqueued"}


async def _handle_push(body: bytes, delivery_id: str | None) -> dict:
    """Keeps persistent memory (ADR-007) fresh -- the answer to 'nothing
    calls upsert_file on a trigger', per docs/adr/ADR-009-ingestion-trigger.md."""
    import json
    payload = json.loads(body)

    pool = await create_pool(_redis_settings)
    try:
        idempotency = IdempotencyStore(pool)
        if delivery_id and await idempotency.seen_before(delivery_id):
            return {"status": "duplicate", "delivery_id": delivery_id}

        push_data = PushWebhookPayload.from_github_payload(payload)
        if not push_data.changed_paths:
            return {"status": "ignored", "reason": "no changed files"}

        await pool.enqueue_job(
            "ingest_job",
            repo=push_data.repository_full_name, changed_paths=push_data.changed_paths,
        )
    finally:
        await pool.aclose()

    return {"status": "enqueued", "job": "ingest_job"}
