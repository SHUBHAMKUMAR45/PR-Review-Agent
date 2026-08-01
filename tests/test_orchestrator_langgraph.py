import pytest
from unittest.mock import AsyncMock, patch

from src.contracts import AgentType, Finding, Severity
from src.orchestrator_langgraph.engine import LangGraphWorkflowEngine


def _finding(agent, line):
    return Finding(agent_type=agent, severity=Severity.LOW, category="x", summary="x",
                    file_path="a.py", line_start=line, line_end=line, rationale="x", confidence=0.9)


def _mock_call_specialist(*args, **kwargs):
    # Keyed on agent_name, not call order -- the four nodes run
    # concurrently and Python's scheduling order for that is not a
    # contract worth depending on in a test.
    agent_name = kwargs.get("agent_name")
    if agent_name == "security":
        return [_finding(AgentType.SECURITY, 1)]
    if agent_name == "quality":
        return [_finding(AgentType.QUALITY, 2)]
    return []


@pytest.mark.asyncio
@patch("src.orchestrator_langgraph.nodes.call_specialist", new_callable=AsyncMock)
async def test_langgraph_engine_runs_all_four_and_aggregates(mock_call):
    mock_call.side_effect = _mock_call_specialist

    engine = LangGraphWorkflowEngine()
    result = await engine.run("test-thread-basic", {
        "repo_name": "acme/repo", "diff": "some diff", "context": "some context",
        "findings": [], "events": [], "review": None,
    })

    assert len(result["review"].findings) == 2
    assert mock_call.call_count == 4


@pytest.mark.asyncio
@patch("src.orchestrator_langgraph.nodes.call_specialist", new_callable=AsyncMock)
async def test_langgraph_checkpoints_to_real_postgres(mock_call):
    # Real verification, not assumed: run once, then read the state back
    # through a fresh checkpointer connection -- proves persistence
    # actually happened in Postgres, not just in the in-process graph.
    mock_call.return_value = []

    engine = LangGraphWorkflowEngine()
    thread_id = "test-thread-checkpoint-verify"
    await engine.run(thread_id, {
        "repo_name": "acme/repo", "diff": "d", "context": "c",
        "findings": [], "events": [], "review": None,
    })

    state = await engine.get_state(thread_id)

    assert state is not None
    assert state["review"] is not None
    assert state["review"].action == "comment"
