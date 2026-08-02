"""
Mocked-client tests for the calling/parsing contract only -- per the
module's own docstring, whether the judge produces SENSIBLE scores
needs a real ANTHROPIC_API_KEY this environment doesn't have. Same
boundary as tests/test_golden_fixtures.py.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.evaluation.judge import judge_finding_quality


@pytest.mark.asyncio
@patch("src.evaluation.judge._client")
async def test_judge_parses_tool_use_into_judgment_result(mock_client):
    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {"quality_score": 0.8, "reasoning": "Cites the specific line and the exploit path."}
    mock_response = MagicMock()
    mock_response.content = [mock_block]
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    result = await judge_finding_quality("some diff", "sql-injection", "user input reaches the query unescaped")

    assert result.quality_score == 0.8
    assert "specific line" in result.reasoning
