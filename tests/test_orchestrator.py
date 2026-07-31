import pytest
from unittest.mock import AsyncMock, patch
from src.orchestrator import run_review
from src.contracts import Finding, AgentType, Severity


def _finding(agent, line):
    # Distinct `line` per call is required: the aggregator correctly dedups
    # findings at the same (file_path, line_start), and this test is
    # verifying fan-out combination, not dedup -- that behavior already has
    # its own test in test_aggregator.py. Same-location fixtures here would
    # silently test the wrong thing.
    return Finding(agent_type=agent, severity=Severity.LOW, category="x", summary="x",
                    file_path="a.py", line_start=line, line_end=line, rationale="x", confidence=0.9)


@pytest.mark.asyncio
@patch("src.orchestrator.run_docs", new_callable=AsyncMock)
@patch("src.orchestrator.run_tests", new_callable=AsyncMock)
@patch("src.orchestrator.run_quality", new_callable=AsyncMock)
@patch("src.orchestrator.run_security", new_callable=AsyncMock)
async def test_run_review_aggregates_all_four_specialists(mock_sec, mock_qual, mock_tests, mock_docs):
    mock_sec.return_value = [_finding(AgentType.SECURITY, line=1)]
    mock_qual.return_value = [_finding(AgentType.QUALITY, line=2)]
    mock_tests.return_value = []
    mock_docs.return_value = []

    review, run_log = await run_review("repo", "diff", "context")

    assert len(review.findings) == 2
    assert review.action == "comment"
