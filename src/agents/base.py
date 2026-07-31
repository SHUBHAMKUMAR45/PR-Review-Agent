import os
import time

from anthropic import AsyncAnthropic

from src.contracts import Finding
from src.observability import RunLog

# Async client is required, not a style choice -- ADR-003's asyncio.gather
# fan-out only actually runs the four specialists concurrently if the
# underlying HTTP calls are async. A sync client here would silently
# serialize all four calls and blow the PRD's latency budget.
#
# .get() with a fallback, not os.environ[...]: the plan's original draft used
# a direct index lookup, which raises KeyError at import time with no key
# set -- that breaks every test that imports this module even though the
# actual API call is mocked in those tests. Real runs (GH Action) still set
# a real secret; this only prevents an import-time crash in dev/test.
_client = AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

FINDING_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "agent_type": {"type": "string", "enum": ["security", "quality", "tests", "docs"]},
                    "severity": {"type": "string", "enum": ["critical", "high", "medium", "low", "info"]},
                    "category": {"type": "string"},
                    "summary": {"type": "string"},
                    "file_path": {"type": "string"},
                    "line_start": {"type": "integer"},
                    "line_end": {"type": "integer"},
                    "rationale": {"type": "string"},
                    "suggestion": {"type": ["string", "null"]},
                    "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                },
                "required": ["agent_type", "severity", "category", "summary", "file_path",
                             "line_start", "line_end", "rationale", "confidence"],
            },
        }
    },
    "required": ["findings"],
}

SHARED_PREAMBLE = (
    "You are reviewing a single pull request diff for {repo_name}. You have been given "
    "the diff and a set of retrieved code snippets from the same repository that are "
    "relevant to what changed -- not the whole repository. Only flag things you can point "
    "to specific evidence for, either in the diff or in the retrieved context. If you are "
    "not confident something is a real issue, either omit it or report it with low "
    "confidence -- do not pad the finding list to seem thorough. Call report_findings with "
    "your results. If there is nothing worth flagging, call it with an empty list."
)


async def call_specialist(
    system_suffix: str, repo_name: str, diff: str, context: str, model: str,
    agent_name: str, run_log: RunLog | None = None,
) -> list[Finding]:
    system = SHARED_PREAMBLE.format(repo_name=repo_name) + "\n\n" + system_suffix
    start = time.monotonic()
    message = await _client.messages.create(
        model=model,
        max_tokens=4096,
        system=system,
        messages=[{"role": "user", "content": f"DIFF:\n{diff}\n\nRETRIEVED CONTEXT:\n{context}"}],
        tools=[{
            "name": "report_findings",
            "description": "Report code review findings for this diff.",
            "input_schema": FINDING_LIST_SCHEMA,
        }],
        tool_choice={"type": "tool", "name": "report_findings"},
    )
    latency_ms = int((time.monotonic() - start) * 1000)
    if run_log is not None:
        run_log.record(agent_name, model, message.usage.input_tokens, message.usage.output_tokens, latency_ms)

    # No try/except around this by design: a forced tool_choice that doesn't
    # come back as a tool_use block is a hard failure for this specialist,
    # per PRD FR6 / testing-and-hitl.md ("fails loudly", never a silent
    # best-guess prose review). Don't wrap this in a fallback later without
    # revisiting that decision explicitly.
    tool_use = next(b for b in message.content if b.type == "tool_use")
    return [Finding(**f) for f in tool_use.input["findings"]]
