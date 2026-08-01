import pytest
import pytest_asyncio
import redis.asyncio as redis

from src.reliability.idempotency import IdempotencyStore


@pytest_asyncio.fixture
async def redis_client():
    client = redis.Redis(host="localhost", port=6379, db=1, decode_responses=True)
    yield client
    await client.flushdb()
    await client.aclose()


@pytest.mark.asyncio
async def test_first_delivery_is_not_seen_before(redis_client):
    store = IdempotencyStore(redis_client)
    assert await store.seen_before("delivery-abc") is False


@pytest.mark.asyncio
async def test_retried_delivery_is_seen_before(redis_client):
    store = IdempotencyStore(redis_client)
    await store.seen_before("delivery-xyz")
    assert await store.seen_before("delivery-xyz") is True
