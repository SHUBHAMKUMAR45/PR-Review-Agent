from src.contracts import AgentType, Finding, Review, Severity
from src.evaluation.regression_gate import check_regression


def _finding(category, file_path="a.py", severity=Severity.HIGH):
    return Finding(agent_type=AgentType.SECURITY, severity=severity, category=category,
                    summary="x", file_path=file_path, line_start=1, line_end=1, rationale="x", confidence=0.9)


def test_identical_runs_pass():
    review = Review(findings=[_finding("sql-injection")], overall_confidence=0.9, has_critical=False, action="comment")
    result = check_regression(review, review)
    assert result.passed is True


def test_missing_finding_fails_recall():
    baseline = Review(findings=[_finding("sql-injection"), _finding("xss", file_path="b.py")],
                       overall_confidence=0.9, has_critical=False, action="comment")
    candidate = Review(findings=[_finding("sql-injection")], overall_confidence=0.9, has_critical=False, action="comment")

    result = check_regression(baseline, candidate)

    assert result.passed is False
    assert "recall" in result.reasons[0]


def test_losing_a_critical_finding_fails_even_if_recall_is_fine():
    baseline = Review(findings=[_finding("sql-injection", severity=Severity.CRITICAL)],
                       overall_confidence=0.9, has_critical=True, action="request_changes")
    candidate = Review(findings=[_finding("sql-injection", severity=Severity.LOW)],
                        overall_confidence=0.9, has_critical=False, action="comment")

    result = check_regression(baseline, candidate)

    assert result.passed is False
    assert any("CRITICAL" in r for r in result.reasons)


def test_downgrade_from_blocking_to_silent_fails():
    baseline = Review(findings=[_finding("sql-injection")], overall_confidence=0.5, has_critical=False, action="request_changes")
    candidate = Review(findings=[_finding("sql-injection")], overall_confidence=0.9, has_critical=False, action="comment")

    result = check_regression(baseline, candidate)

    assert result.passed is False
    assert any("blocked" in r for r in result.reasons)


def test_empty_baseline_with_empty_candidate_passes():
    empty = Review(findings=[], overall_confidence=1.0, has_critical=False, action="comment")
    result = check_regression(empty, empty)
    assert result.passed is True
