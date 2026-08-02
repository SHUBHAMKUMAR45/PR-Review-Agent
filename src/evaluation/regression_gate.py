"""
Compares a new run's results against a baseline and decides pass/fail
for CI -- pure comparison logic, no LLM call, fully deterministic and
testable. This is the piece that actually gates a prompt change from
shipping if it regresses recall on the golden fixtures.
"""
from dataclasses import dataclass, field

from src.contracts import Review


@dataclass
class RegressionResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)


def check_regression(
    baseline: Review, candidate: Review,
    min_findings_recall: float = 1.0,
) -> RegressionResult:
    """A finding in the baseline is 'recalled' if the candidate has a
    finding with the same category on the same file -- exact confidence/
    line match isn't required, since prompt wording changes can
    legitimately shift phrasing without losing the actual catch."""
    reasons = []

    baseline_keys = {(f.category, f.file_path) for f in baseline.findings}
    candidate_keys = {(f.category, f.file_path) for f in candidate.findings}

    missing = baseline_keys - candidate_keys
    if baseline_keys:
        recall = 1.0 - (len(missing) / len(baseline_keys))
    else:
        recall = 1.0

    if recall < min_findings_recall:
        reasons.append(f"recall {recall:.0%} below required {min_findings_recall:.0%} -- missing: {sorted(missing)}")

    if baseline.has_critical and not candidate.has_critical:
        reasons.append("baseline had a CRITICAL finding; candidate has none -- likely regression, not improvement")

    if baseline.action == "request_changes" and candidate.action == "comment":
        reasons.append("baseline blocked (request_changes); candidate would now pass silently (comment)")

    return RegressionResult(passed=len(reasons) == 0, reasons=reasons)
