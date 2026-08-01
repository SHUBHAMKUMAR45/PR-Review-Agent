import asyncio

import pytest

from src.reliability.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, CircuitState
from src.reliability.retry import retry_with_backoff
from src.reliability.timeout import OperationTimeoutError, with_timeout


@pytest.mark.asyncio
async def test_retry_succeeds_after_transient_failures():
    attempts = {"count": 0}

    @retry_with_backoff(max_attempts=3, base_delay=0.01)
    async def flaky():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise ValueError("transient")
        return "ok"

    assert await flaky() == "ok"
    assert attempts["count"] == 3


@pytest.mark.asyncio
async def test_retry_gives_up_after_max_attempts():
    @retry_with_backoff(max_attempts=2, base_delay=0.01)
    async def always_fails():
        raise ValueError("permanent")

    with pytest.raises(ValueError):
        await always_fails()


@pytest.mark.asyncio
async def test_circuit_breaker_opens_after_threshold_and_refuses_further_calls():
    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=60)

    async def failing():
        raise RuntimeError("down")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            await breaker.call(failing)

    assert breaker.state == CircuitState.OPEN
    with pytest.raises(CircuitBreakerOpenError):
        await breaker.call(failing)


@pytest.mark.asyncio
async def test_circuit_breaker_recovers_after_cooldown():
    breaker = CircuitBreaker(failure_threshold=1, cooldown_seconds=0.05)

    async def failing():
        raise RuntimeError("down")

    with pytest.raises(RuntimeError):
        await breaker.call(failing)
    assert breaker.state == CircuitState.OPEN

    await asyncio.sleep(0.1)
    assert breaker.state == CircuitState.HALF_OPEN

    async def succeeding():
        return "recovered"

    assert await breaker.call(succeeding) == "recovered"
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.asyncio
async def test_timeout_raises_on_slow_operation():
    async def slow():
        await asyncio.sleep(1.0)

    with pytest.raises(OperationTimeoutError):
        await with_timeout(slow(), seconds=0.05)


@pytest.mark.asyncio
async def test_timeout_passes_through_fast_operation():
    async def fast():
        return "done"

    assert await with_timeout(fast(), seconds=1.0) == "done"
