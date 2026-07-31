import pytest
from unittest.mock import AsyncMock, patch
from src.agents.specialists import run_security, run_docs
from src.observability import RunLog


@pytest.mark.asyncio
@patch("src.agents.specialists.call_specialist", new_callable=AsyncMock)
async def test_run_security_uses_sonnet(mock_call):
    mock_call.return_value = []
    run_log = RunLog()
    await run_security("repo", "diff", "context", run_log)
    _, kwargs = mock_call.call_args
    assert kwargs["model"] == "claude-sonnet-4-6"
    assert kwargs["agent_name"] == "security"


@pytest.mark.asyncio
@patch("src.agents.specialists.call_specialist", new_callable=AsyncMock)
async def test_run_docs_uses_haiku(mock_call):
    mock_call.return_value = []
    run_log = RunLog()
    await run_docs("repo", "diff", "context", run_log)
    _, kwargs = mock_call.call_args
    assert kwargs["model"] == "claude-haiku-4-5-20251001"
