import asyncio
from typing import Awaitable, TypeVar

T = TypeVar("T")


class OperationTimeoutError(Exception):
    pass


async def with_timeout(coro: Awaitable[T], seconds: float) -> T:
    try:
        return await asyncio.wait_for(coro, timeout=seconds)
    except asyncio.TimeoutError:
        raise OperationTimeoutError(f"operation exceeded {seconds}s timeout") from None
