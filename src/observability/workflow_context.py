"""ContextVar for the current review_id, so deeply-nested async calls
don't need review_id threaded through every function signature just to
tag events with it."""
from contextvars import ContextVar
import uuid

current_review_id: ContextVar[uuid.UUID | None] = ContextVar("current_review_id", default=None)
