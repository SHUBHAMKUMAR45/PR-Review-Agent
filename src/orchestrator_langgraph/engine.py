"""
LangGraph implementation of core.workflow_engine.WorkflowEngine.

Checkpointed to Postgres, not Redis. The original design's rationale for
Redis checkpointing was "the same Redis the queue already uses" -- there
is no Redis-backed queue in this trigger model (ADR-001), so that
argument doesn't transfer. Reusing the Postgres already provisioned and
tested (docs/adr/ADR-007) is the equivalent move, not an arbitrary swap.
"""
from typing import Any

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from src.core.workflow_engine import WorkflowEngine
from src.database.engine import DATABASE_URL
from src.orchestrator_langgraph.graph import build_graph

# langgraph's checkpointer wants a plain postgres:// DSN, not the
# +asyncpg SQLAlchemy variant used elsewhere in this codebase.
_CHECKPOINT_DSN = DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


class LangGraphWorkflowEngine(WorkflowEngine):
    async def run(self, workflow_id: str, input_data: dict[str, Any]) -> dict[str, Any]:
        async with AsyncPostgresSaver.from_conn_string(_CHECKPOINT_DSN) as checkpointer:
            await checkpointer.setup()
            graph = build_graph().compile(checkpointer=checkpointer)
            config = {"configurable": {"thread_id": workflow_id}}
            return await graph.ainvoke(input_data, config=config)

    async def resume(self, workflow_id: str, state: dict[str, Any]) -> dict[str, Any]:
        async with AsyncPostgresSaver.from_conn_string(_CHECKPOINT_DSN) as checkpointer:
            graph = build_graph().compile(checkpointer=checkpointer)
            config = {"configurable": {"thread_id": workflow_id}}
            return await graph.ainvoke(None, config=config)

    async def get_state(self, workflow_id: str) -> dict[str, Any] | None:
        async with AsyncPostgresSaver.from_conn_string(_CHECKPOINT_DSN) as checkpointer:
            graph = build_graph().compile(checkpointer=checkpointer)
            config = {"configurable": {"thread_id": workflow_id}}
            snapshot = await graph.aget_state(config)
            return dict(snapshot.values) if snapshot else None
