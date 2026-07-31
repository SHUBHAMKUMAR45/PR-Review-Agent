from enum import Enum
from pydantic import BaseModel, Field


class AgentType(str, Enum):
    SECURITY = "security"
    QUALITY = "quality"
    TESTS = "tests"
    DOCS = "docs"


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Finding(BaseModel):
    agent_type: AgentType
    severity: Severity
    category: str
    summary: str = Field(..., max_length=200)
    file_path: str
    line_start: int
    line_end: int
    rationale: str
    suggestion: str | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)


class Review(BaseModel):
    findings: list[Finding]
    overall_confidence: float
    has_critical: bool
    action: str  # "comment" | "request_changes"
