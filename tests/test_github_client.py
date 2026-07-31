import pytest
from unittest.mock import AsyncMock, MagicMock
from src.github_client import GitHubClient, MARKER
from src.contracts import Review, Finding, AgentType, Severity


def _mock_response(status_code=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data if json_data is not None else {}
    resp.text = text
    resp.raise_for_status = MagicMock()
    return resp


@pytest.mark.asyncio
async def test_finds_and_updates_existing_bot_comment():
    mock_http = AsyncMock()
    mock_http.get.return_value = _mock_response(json_data=[{"id": 42, "body": f"{MARKER}\nold content"}])
    mock_http.patch.return_value = _mock_response()

    client = GitHubClient("tok", "acme", "repo", http_client=mock_http)
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")

    await client.post_or_update_summary(pr_number=5, review=review, cost_usd=0.01, latency_ms=1000)

    mock_http.patch.assert_called_once()
    assert "issues/comments/42" in mock_http.patch.call_args[0][0]
    assert mock_http.post.call_count == 0


@pytest.mark.asyncio
async def test_posts_new_comment_when_none_exists():
    mock_http = AsyncMock()
    mock_http.get.return_value = _mock_response(json_data=[])
    mock_http.post.return_value = _mock_response()

    client = GitHubClient("tok", "acme", "repo", http_client=mock_http)
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")

    await client.post_or_update_summary(pr_number=5, review=review, cost_usd=0.01, latency_ms=1000)

    mock_http.post.assert_called_once()
    assert mock_http.patch.call_count == 0


@pytest.mark.asyncio
async def test_submit_review_uses_request_changes_event_when_flagged():
    mock_http = AsyncMock()
    mock_http.post.return_value = _mock_response(status_code=200)

    client = GitHubClient("tok", "acme", "repo", http_client=mock_http)
    finding = Finding(agent_type=AgentType.SECURITY, severity=Severity.CRITICAL, category="x",
                       summary="x", file_path="a.py", line_start=1, line_end=1, rationale="x", confidence=0.9)
    review = Review(findings=[finding], overall_confidence=0.9, has_critical=True, action="request_changes")

    await client.submit_review(pr_number=5, commit_sha="abc123", review=review)

    _, kwargs = mock_http.post.call_args
    assert kwargs["json"]["event"] == "REQUEST_CHANGES"


@pytest.mark.asyncio
async def test_submit_review_falls_back_on_422_instead_of_losing_the_review():
    mock_http = AsyncMock()
    mock_http.post.side_effect = [_mock_response(status_code=422), _mock_response(status_code=200)]

    client = GitHubClient("tok", "acme", "repo", http_client=mock_http)
    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")

    await client.submit_review(pr_number=5, commit_sha="abc123", review=review)

    assert mock_http.post.call_count == 2
    second_call_json = mock_http.post.call_args_list[1].kwargs["json"]
    assert "comments" not in second_call_json
