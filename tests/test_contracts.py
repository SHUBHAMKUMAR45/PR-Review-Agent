import pytest
from pydantic import ValidationError
from src.contracts import Finding, AgentType, Severity


def test_finding_accepts_valid_data():
    f = Finding(
        agent_type=AgentType.SECURITY,
        severity=Severity.CRITICAL,
        category="sql-injection",
        summary="Unescaped input in query",
        file_path="src/db.py",
        line_start=10,
        line_end=12,
        rationale="User input concatenated directly into SQL string",
        confidence=0.9,
    )
    assert f.severity == Severity.CRITICAL
    assert f.confidence == 0.9


def test_finding_rejects_confidence_above_one():
    with pytest.raises(ValidationError):
        Finding(
            agent_type=AgentType.SECURITY, severity=Severity.LOW, category="x",
            summary="x", file_path="a.py", line_start=1, line_end=1,
            rationale="x", confidence=1.5,
        )
