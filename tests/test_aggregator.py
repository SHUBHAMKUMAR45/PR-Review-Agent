from src.aggregator import aggregate
from src.contracts import Finding, AgentType, Severity


def _finding(agent, severity, confidence, file_path="a.py", line=1):
    return Finding(
        agent_type=agent, severity=severity, category="x", summary="x",
        file_path=file_path, line_start=line, line_end=line,
        rationale="x", confidence=confidence,
    )


def test_agreement_dedups_and_boosts_confidence():
    findings = [
        _finding(AgentType.SECURITY, Severity.HIGH, 0.6),
        _finding(AgentType.QUALITY, Severity.HIGH, 0.5),
    ]
    review = aggregate(findings)
    assert len(review.findings) == 1
    assert review.findings[0].confidence == 0.7


def test_any_critical_forces_request_changes():
    review = aggregate([_finding(AgentType.SECURITY, Severity.CRITICAL, 0.95)])
    assert review.action == "request_changes"


def test_clean_diff_defaults_to_comment():
    review = aggregate([])
    assert review.action == "comment"
    assert review.has_critical is False


def test_low_confidence_without_critical_still_requests_changes():
    review = aggregate([_finding(AgentType.DOCS, Severity.INFO, 0.3)])
    assert review.action == "request_changes"
