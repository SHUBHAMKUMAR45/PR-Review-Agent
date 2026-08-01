import asyncio
import functools
import random


def retry_with_backoff(
    max_attempts: int = 3, base_delay: float = 0.1, max_delay: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
):
    """Exponential backoff with jitter. Re-raises the last exception once
    max_attempts is exhausted -- callers still see real failures, this
    only smooths over transient ones (L8's tool/API timeout defense)."""

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except exceptions:
                    if attempt == max_attempts - 1:
                        raise
                    delay = min(max_delay, base_delay * (2 ** attempt)) + random.uniform(0, base_delay)
                    await asyncio.sleep(delay)
        return wrapper
    return decorator
