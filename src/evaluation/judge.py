"""
LLM-as-judge: scores a Finding's rationale quality against the diff it's
about, for dimensions the golden-fixture tests can't check mechanically
-- is the rationale actually well-reasoned, or just correctly
categorized. Uses the same forced tool-use pattern as agents/base.py
(ADR-005), not a second, different calling convention.

Same honesty boundary as the golden fixtures (docs/testing-and-hitl.md):
this needs a real ANTHROPIC_API_KEY to produce a real judgment. Tests
here verify the parsing/calling contract with a mocked client -- they do
NOT verify the judge actually produces sensible scores, which requires
a real model call this environment can't make.
"""
from anthropic import AsyncAnthropic
import os

from pydantic import BaseModel, Field

_client = AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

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
    message = await _client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=512,
        system=JUDGE_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": f"DIFF:\n{diff}\n\nFINDING CATEGORY: {category}\nRATIONALE TO JUDGE:\n{rationale}",
        }],
        tools=[{"name": "report_judgment", "description": "Report the quality judgment.", "input_schema": JUDGE_SCHEMA}],
        tool_choice={"type": "tool", "name": "report_judgment"},
    )
    tool_use = next(b for b in message.content if b.type == "tool_use")
    return JudgmentResult(**tool_use.input)
