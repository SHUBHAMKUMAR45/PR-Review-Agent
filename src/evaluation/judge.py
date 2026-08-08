"""
LLM-as-judge: scores a Finding's rationale quality against the diff it's
about, for dimensions the golden-fixture tests can't check mechanically
-- is the rationale actually well-reasoned, or just correctly
categorized. Uses the same forced tool-use pattern as agents/base.py
(ADR-005), not a second, different calling convention.

Same honesty boundary as the golden fixtures (docs/testing-and-hitl.md):
this needs a real MISTRAL_API_KEY to produce a real judgment. Tests
here verify the parsing/calling contract with a mocked client -- they do
NOT verify the judge actually produces sensible scores, which requires
a real model call this environment can't make.
"""
from mistralai.client import Mistral
import os

from pydantic import BaseModel, Field

_client = Mistral(
    api_key=os.environ.get("MISTRAL_API_KEY", ""),
    server_url=os.environ.get("MISTRAL_API_URL", None)
)

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "quality_score": {"type": "number", "minimum": 0.0, "maximum": 1.0,
                           "description": "0=rationale is generic or unsupported, 1=specific and well-evidenced"},
        "reasoning": {"type": "string", "description": "Why this score, in one or two sentences"},
    },
    "required": ["quality_score", "reasoning"],
}

JUDGE_SYSTEM_PROMPT = (
    "You are evaluating the QUALITY of a code review finding's rationale, not whether "
    "the finding is correct (assume it already is). A high-quality rationale cites "
    "specific evidence from the diff or context (a line, a pattern, a concrete "
    "consequence). A low-quality rationale is generic and could apply to almost any "
    "finding of that category ('this could be a security issue' with no specifics). "
    "Call report_judgment with your score and reasoning."
)


class JudgmentResult(BaseModel):
    quality_score: float = Field(..., ge=0.0, le=1.0)
    reasoning: str


async def judge_finding_quality(diff: str, category: str, rationale: str) -> JudgmentResult:
    model = os.environ.get("MISTRAL_MODEL", "mistral-large-latest")
    chat_response = await _client.chat.parse_async(
        model=model,
        max_tokens=512,
        messages=[
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"DIFF:\n{diff}\n\nFINDING CATEGORY: {category}\nRATIONALE TO JUDGE:\n{rationale}",
            }
        ],
        response_format=JudgmentResult,
    )
    result = chat_response.choices[0].message.parsed
    if result is None:
        raise ValueError("Failed to parse judgment from Mistral response.")
    return result
