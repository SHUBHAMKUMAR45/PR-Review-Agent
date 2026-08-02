import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_type: str
    severity: str
    category: str
    summary: str
    file_path: str
    line_start: int
    line_end: int
    rationale: str
    suggestion: str | None
    confidence: float


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repo: str
    pr_number: int
    base_sha: str
    head_sha: str
    overall_confidence: float
    has_critical: bool
    action: str
    created_at: datetime
    findings: list[FindingOut]


class CostSummaryOut(BaseModel):
    total_cost_usd: float
    by_agent: dict[str, float]


class HITLReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    review_id: uuid.UUID
    status: str
    assigned_to: str | None
    created_at: datetime


class ResolveRequest(BaseModel):
    status: str


class DisputeRequest(BaseModel):
    finding_id: uuid.UUID
    disputed_by: str
    comment: str | None = None
