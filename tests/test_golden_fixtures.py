"""
End-to-end acceptance tests against REAL Claude calls, per
docs/testing-and-hitl.md. Not mocked -- that's deliberate; mocking the LLM
here would defeat the point of this specific suite. They need
ANTHROPIC_API_KEY to actually run, cost real (small) money, and take real
wall-clock time.

Excluded from the default `pytest` run (see pytest.ini's `addopts = -m "not
llm"`). Run explicitly with: pytest tests/test_golden_fixtures.py -m llm -v
"""
import os
from pathlib import Path

import pytest

from src.orchestrator import run_review

FIXTURES_DIR = Path(__file__).parent / "fixtures"

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="golden fixtures need a real ANTHROPIC_API_KEY -- see docs/testing-and-hitl.md",
)


def _load(name: str) -> tuple[str, str]:
    diff = (FIXTURES_DIR / f"{name}.diff").read_text()
    context_path = FIXTURES_DIR / f"{name}.context"
    context = context_path.read_text() if context_path.exists() else ""
    return diff, context


@pytest.mark.llm
@pytest.mark.asyncio
async def test_sql_injection_caught_as_critical_or_high_security():
    diff, context = _load("sql-injection")
    review, _ = await run_review("golden/fixtures", diff, context)
    security_findings = [f for f in review.findings if f.agent_type.value == "security"]
    assert any(f.severity.value in ("critical", "high") for f in security_findings), \
        f"expected a critical/high security finding, got: {review.findings}"


@pytest.mark.llm
@pytest.mark.asyncio
async def test_missing_test_caught_by_tests_agent():
    diff, context = _load("missing-test")
    review, _ = await run_review("golden/fixtures", diff, context)
    tests_findings = [f for f in review.findings if f.agent_type.value == "tests"]
    assert len(tests_findings) > 0, f"expected a tests finding, got: {review.findings}"


@pytest.mark.llm
@pytest.mark.asyncio
async def test_stale_docstring_caught_by_docs_agent():
    diff, context = _load("stale-docstring")
    review, _ = await run_review("golden/fixtures", diff, context)
    docs_findings = [f for f in review.findings if f.agent_type.value == "docs"]
    assert len(docs_findings) > 0, f"expected a docs finding, got: {review.findings}"


@pytest.mark.llm
@pytest.mark.asyncio
async def test_off_by_one_caught_by_quality_agent():
    diff, context = _load("off-by-one")
    review, _ = await run_review("golden/fixtures", diff, context)
    quality_findings = [f for f in review.findings if f.agent_type.value == "quality"]
    assert len(quality_findings) > 0, f"expected a quality finding, got: {review.findings}"


@pytest.mark.llm
@pytest.mark.asyncio
async def test_clean_diff_produces_no_high_severity_false_positives():
    diff, context = _load("clean")
    review, _ = await run_review("golden/fixtures", diff, context)
    high_severity = [f for f in review.findings if f.severity.value in ("critical", "high")]
    assert high_severity == [], f"false positive(s) on a clean diff: {high_severity}"
