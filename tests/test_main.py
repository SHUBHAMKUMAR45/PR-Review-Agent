import pytest
from unittest.mock import AsyncMock, patch

from src.main import review_local_diff
from src.contracts import Review, Finding, AgentType, Severity
from src.observability import RunLog


@pytest.mark.asyncio
@patch("src.main.run_review", new_callable=AsyncMock)
async def test_review_local_diff_returns_1_when_request_changes(mock_run_review, tmp_path, capsys):
    finding = Finding(agent_type=AgentType.SECURITY, severity=Severity.CRITICAL, category="x",
                       summary="x", file_path="a.py", line_start=1, line_end=1, rationale="x", confidence=0.9)
    review = Review(findings=[finding], overall_confidence=0.9, has_critical=True, action="request_changes")
    mock_run_review.return_value = (review, RunLog())

    diff_file = tmp_path / "sample.diff"
    diff_file.write_text("--- a/a.py\n+++ b/a.py\n")

    exit_code = await review_local_diff(diff_file)

    assert exit_code == 1
    assert "request_changes" in capsys.readouterr().out


@pytest.mark.asyncio
@patch("src.main.run_review", new_callable=AsyncMock)
async def test_review_local_diff_returns_0_when_comment(mock_run_review, tmp_path):
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    mock_run_review.return_value = (review, RunLog())

    diff_file = tmp_path / "sample.diff"
    diff_file.write_text("--- a/a.py\n+++ b/a.py\n")

    exit_code = await review_local_diff(diff_file)

    assert exit_code == 0
