import time
from enum import Enum


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpenError(Exception):
    pass


class CircuitBreaker:
    """Trip after N consecutive failures, refuse calls for a cooldown
    window, then allow one trial call. For a dead upstream (LLM provider
    or GitHub API) this stops hammering a service that's already down,
    per the L8 catalog's tool/API timeout defense."""

    def __init__(self, failure_threshold: int = 5, cooldown_seconds: float = 30.0):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._failure_count = 0
        self._state = CircuitState.CLOSED
        self._opened_at: float | None = None

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN and self._opened_at is not None:
            if time.monotonic() - self._opened_at >= self.cooldown_seconds:
                self._state = CircuitState.HALF_OPEN
        return self._state

    async def call(self, func, *args, **kwargs):
        if self.state == CircuitState.OPEN:
            raise CircuitBreakerOpenError("circuit is open, refusing call")
        try:
            result = await func(*args, **kwargs)
        except Exception:
            self._failure_count += 1
            if self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN
                self._opened_at = time.monotonic()
            raise
        else:
            self._failure_count = 0
            self._state = CircuitState.CLOSED
            return result
