import pytest
from pathlib import Path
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


import subprocess
from src.main import _build_context, review_pr
from src.contracts import Review
from src.observability import RunLog


def _fake_embed(text: str) -> list[float]:
    return [len(text) % 10, (ord(text[0]) if text else 0) % 10]


def _init_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    return tmp_path


@patch("src.main.embed", side_effect=_fake_embed)
def test_build_context_returns_relevant_chunks(mock_embed, tmp_path):
    # This was a real gap: indexing.py and hybrid.py were unit-tested in
    # isolation, but nothing verified main.py actually wires
    # scope-detection -> chunking -> indexing -> retrieval together.
    repo = _init_repo(tmp_path)
    (repo / "db.py").write_text("def run_query(sql):\n    cursor.execute(sql)\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=repo, check=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                               text=True, check=True).stdout.strip()

    (repo / "db.py").write_text("def run_query(sql):\n    cursor.execute(sql, [])\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "change"], cwd=repo, check=True)
    head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                               text=True, check=True).stdout.strip()

    context = _build_context(repo, base_sha, head_sha)

    assert "run_query" in context


@patch("src.main.embed", side_effect=_fake_embed)
def test_build_context_empty_when_no_python_files_changed(mock_embed, tmp_path):
    repo = _init_repo(tmp_path)
    (repo / "readme.md").write_text("hello")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=repo, check=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                               text=True, check=True).stdout.strip()

    (repo / "readme.md").write_text("hello world")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "change"], cwd=repo, check=True)
    head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                               text=True, check=True).stdout.strip()

    context = _build_context(repo, base_sha, head_sha)

    assert context == ""


@pytest.mark.asyncio
@patch("src.main.run_review", new_callable=AsyncMock)
@patch("src.main._build_context")
@patch("src.main.GitHubClient")
async def test_review_pr_calls_full_pipeline_in_order(mock_gh_cls, mock_build_context, mock_run_review, tmp_path):
    # The GH-Action-triggered path (review_pr) had zero coverage before this
    # -- only the --local-diff path was tested. This is the actual path the
    # workflow YAML invokes in production.
    mock_gh = AsyncMock()
    mock_gh_cls.return_value = mock_gh
    mock_gh.get_diff.return_value = "--- a/x.py\n+++ b/x.py\n"
    mock_build_context.return_value = "some context"

    review = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    mock_run_review.return_value = (review, RunLog())

    exit_code = await review_pr(tmp_path, "acme", "repo", 7, "base", "head", "tok")

    assert exit_code == 0
    mock_gh.get_diff.assert_called_once_with(7)
    mock_run_review.assert_called_once()
    mock_gh.post_or_update_summary.assert_called_once()
    mock_gh.submit_review.assert_called_once_with(7, "head", review)
    mock_gh.aclose.assert_called_once()
