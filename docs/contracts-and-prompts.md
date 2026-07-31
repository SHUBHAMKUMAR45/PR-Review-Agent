# Structured Output Contracts & System Prompts

## The `Finding` contract

Every specialist returns a list of these. This is the only thing the aggregator trusts — not prose.

```python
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
    category: str = Field(..., description="e.g. 'sql-injection', 'missing-test', 'undocumented-api'")
    summary: str = Field(..., max_length=200)
    file_path: str
    line_start: int
    line_end: int
    rationale: str = Field(..., description="Why this is a problem, citing what was retrieved — not just asserted")
    suggestion: str | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)


class Review(BaseModel):
    findings: list[Finding]
    overall_confidence: float
    has_critical: bool
    action: str  # "comment" | "request_changes" — set by the aggregator, never by the LLM
```

`confidence` is the specialist's own self-assessment. Treat it as a weak signal on its own — LLM-reported confidence is not well-calibrated. When two independent specialists flag the same file+line, that agreement is a stronger confidence signal than either agent's self-report; the aggregator weights agreement over self-report when they disagree (see below).

## Tool-use schema (Anthropic API)

Each specialist call forces a tool call named `report_findings`, with `input_schema` generated from `list[Finding]` via `Finding.model_json_schema()`, and `tool_choice={"type": "tool", "name": "report_findings"}`. There is no free-text fallback path — if the model doesn't call the tool, that's a hard failure for that specialist run, not a best-effort prose review to salvage.

## System prompts

**Shared preamble**, prepended to all four specialists:

> You are reviewing a single pull request diff for {repo_name}. You have been given the diff and a set of retrieved code snippets from the same repository that are relevant to what changed — not the whole repository. Only flag things you can point to specific evidence for, either in the diff or in the retrieved context. If you are not confident something is a real issue, either omit it or report it with low confidence — do not pad the finding list to seem thorough. Call `report_findings` with your results. If there is nothing worth flagging, call it with an empty list.

**Security specialist**, appended:

> Focus only on: injection (SQL, command, template), hardcoded secrets or credentials, auth/authz bypass, unsafe deserialization, missing input validation on anything that reaches a shell, query, or filesystem call. Do not flag style issues, even security-adjacent ones like "use a constant-time compare," unless the retrieved context shows this code path actually handles secrets. A theoretical vulnerability with no evidence it's reachable from this diff is a LOW, not a CRITICAL — reachability is what earns CRITICAL.

**Quality specialist**, appended:

> Focus only on: correctness bugs (logic errors, off-by-one, incorrect null/None handling), and complexity that isn't justified by what the retrieved context shows this function needs to do. Do not flag pure style preferences (naming, formatting) — assume a linter already runs. A "this could be refactored" observation without a concrete bug is INFO at most.

**Tests specialist**, appended:

> You are reading test files and source changes, not running anything. Focus on: new logic in the diff with no corresponding test change, and edge cases visible in the diff (empty input, boundary values, error paths) that the diff's own tests don't cover. Do not assume test coverage elsewhere in the repo doesn't exist just because it's outside the retrieved context — say "not visible in retrieved context," not "missing," when you're not sure.

**Docs specialist**, appended:

> Focus only on: public functions/classes/endpoints in the diff with no docstring or comment explaining intent (not implementation — the code already shows implementation), and comments/docstrings elsewhere in the retrieved context that the diff makes false by changing behavior they describe. Do not require documentation for private/internal helpers unless the retrieved context shows a project convention of documenting those too.

## Aggregator logic (deterministic — not an LLM call)

1. Collect all `Finding`s from the four specialists.
2. Group by `(file_path, line_start)`. Where 2+ agents flag the same location: keep the highest-severity finding, boost its confidence by agreement — `min(1.0, max_confidence + 0.1 * (n_agreeing - 1))` — and merge rationale text from each agreeing agent.
3. `has_critical = any(f.severity == CRITICAL for f in findings)`.
4. `overall_confidence` = a weighted average that weights CRITICAL/HIGH findings more heavily than INFO — a low-confidence CRITICAL should not get diluted into a comfortable average by ten confident INFO findings.
5. `action = "request_changes" if has_critical or overall_confidence < 0.75 else "comment"`.

Step 2's boost constant and step 4's weighting are first-guess heuristics, not derived numbers. Write them, then check them against the golden PR set in `docs/testing-and-hitl.md` before trusting either in an interview answer.
