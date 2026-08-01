import operator
from typing import Annotated, TypedDict

from src.contracts import Finding, Review


class ReviewState(TypedDict):
    repo_name: str
    diff: str
    context: str
    findings: Annotated[list[Finding], operator.add]
    events: Annotated[list[dict], operator.add]
    review: Review | None
