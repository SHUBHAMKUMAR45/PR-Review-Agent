import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.agents.base import call_specialist
from src.observability import RunLog


@pytest.mark.asyncio
@patch("src.agents.base._client")
async def test_call_specialist_parses_tool_use_into_findings(mock_client):
    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {"findings": [{
        "agent_type": "security", "severity": "critical", "category": "sql-injection",
        "summary": "test", "file_path": "a.py", "line_start": 1, "line_end": 1,
        "rationale": "test", "confidence": 0.9,
    }]}
    mock_response = MagicMock()
    mock_response.content = [mock_block]
    mock_response.usage.input_tokens = 500
    mock_response.usage.output_tokens = 100
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    run_log = RunLog()
    findings = await call_specialist(
        "suffix", "repo", "diff", "context", model="claude-sonnet-4-6",
        agent_name="security", run_log=run_log,
    )

    assert len(findings) == 1
    assert findings[0].category == "sql-injection"
    assert len(run_log.events) == 1
    assert run_log.events[0]["agent"] == "security"
