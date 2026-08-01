"""
Idempotency for webhook delivery: GitHub retries deliveries that don't
get a fast 2xx response, each retry carrying the same X-GitHub-Delivery
UUID. This checks-and-marks that ID in Redis so a retry is acknowledged
and dropped, not reprocessed -- the idempotency-gap defense from L8.
"""
import redis.asyncio as redis


class IdempotencyStore:
    def __init__(self, redis_client: "redis.Redis", ttl_seconds: int = 86400):
        self._redis = redis_client
        self._ttl = ttl_seconds

    async def seen_before(self, delivery_id: str) -> bool:
        # SET NX is atomic -- only one caller ever gets "newly set" for a
        # given key, which is what makes this safe under concurrent
        # retries hitting ingress at the same time, not just sequential ones.
        was_set = await self._redis.set(f"idempotency:{delivery_id}", "1", nx=True, ex=self._ttl)
        return not was_set
