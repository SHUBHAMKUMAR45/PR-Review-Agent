"""
Abstract orchestration interface.

Lineage: the original design's ADR-001 chose LangGraph specifically
*because* it could hide behind an interface like this one -- pick the
cheap implementation now, swap it later without touching the rest of the
codebase. The MVP's asyncio.gather (src/orchestrator.py) satisfied that
informally. This formal ABC is what src/orchestrator_langgraph.py
implements to become a real, swappable alternative -- see
docs/adr/ADR-008-langgraph-orchestrator.md.
"""
from abc import ABC, abstractmethod
from typing import Any


class WorkflowEngine(ABC):
    @abstractmethod
    async def run(self, workflow_id: str, input_data: dict[str, Any]) -> dict[str, Any]:
        """Start a new workflow run and return its final result."""

    @abstractmethod
    async def resume(self, workflow_id: str, state: dict[str, Any]) -> dict[str, Any]:
        """Resume a workflow from a saved checkpoint state."""

    @abstractmethod
    async def get_state(self, workflow_id: str) -> dict[str, Any] | None:
        """Return the last checkpointed state for a workflow, or None."""
