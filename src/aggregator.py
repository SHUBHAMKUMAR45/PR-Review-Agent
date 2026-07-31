from collections import defaultdict

from src.contracts import Finding, Review, Severity

SEVERITY_WEIGHT = {
    Severity.CRITICAL: 5.0,
    Severity.HIGH: 3.0,
    Severity.MEDIUM: 2.0,
    Severity.LOW: 1.0,
    Severity.INFO: 0.5,
}

# ADR-004: provisional threshold, not calibrated. Revisit against real
# precision/recall once the golden fixtures in docs/testing-and-hitl.md run.
CONFIDENCE_THRESHOLD = 0.75
AGREEMENT_BOOST = 0.1


def _dedup(findings: list[Finding]) -> list[Finding]:
    groups: dict[tuple[str, int], list[Finding]] = defaultdict(list)
    for f in findings:
        groups[(f.file_path, f.line_start)].append(f)

    deduped = []
    for group in groups.values():
        best = max(group, key=lambda f: SEVERITY_WEIGHT[f.severity])
        if len(group) > 1:
            boosted = min(1.0, best.confidence + AGREEMENT_BOOST * (len(group) - 1))
            merged_rationale = " | ".join(f"[{f.agent_type.value}] {f.rationale}" for f in group)
            best = best.model_copy(update={"confidence": boosted, "rationale": merged_rationale})
        deduped.append(best)
    return deduped


def aggregate(findings: list[Finding]) -> Review:
    deduped = _dedup(findings)
    has_critical = any(f.severity == Severity.CRITICAL for f in deduped)

    if deduped:
        total_weight = sum(SEVERITY_WEIGHT[f.severity] for f in deduped)
        overall_confidence = sum(f.confidence * SEVERITY_WEIGHT[f.severity] for f in deduped) / total_weight
    else:
        overall_confidence = 1.0

    action = "request_changes" if (has_critical or overall_confidence < CONFIDENCE_THRESHOLD) else "comment"

    return Review(findings=deduped, overall_confidence=overall_confidence,
                  has_critical=has_critical, action=action)
