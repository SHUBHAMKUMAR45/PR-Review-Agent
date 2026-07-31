from src.agents.base import call_specialist
from src.contracts import Finding
from src.observability import RunLog

SECURITY_PROMPT = (
    "Focus only on: injection (SQL, command, template), hardcoded secrets or "
    "credentials, auth/authz bypass, unsafe deserialization, missing input validation "
    "on anything that reaches a shell, query, or filesystem call. Do not flag style "
    "issues, even security-adjacent ones like \"use a constant-time compare,\" unless "
    "the retrieved context shows this code path actually handles secrets. A "
    "theoretical vulnerability with no evidence it's reachable from this diff is a "
    "LOW, not a CRITICAL -- reachability is what earns CRITICAL."
)

QUALITY_PROMPT = (
    "Focus only on: correctness bugs (logic errors, off-by-one, incorrect null/None "
    "handling), and complexity that isn't justified by what the retrieved context "
    "shows this function needs to do. Do not flag pure style preferences (naming, "
    "formatting) -- assume a linter already runs. A \"this could be refactored\" "
    "observation without a concrete bug is INFO at most."
)

TESTS_PROMPT = (
    "You are reading test files and source changes, not running anything. Focus on: "
    "new logic in the diff with no corresponding test change, and edge cases visible "
    "in the diff (empty input, boundary values, error paths) that the diff's own "
    "tests don't cover. Do not assume test coverage elsewhere in the repo doesn't "
    "exist just because it's outside the retrieved context -- say \"not visible in "
    "retrieved context,\" not \"missing,\" when you're not sure."
)

DOCS_PROMPT = (
    "Focus only on: public functions/classes/endpoints in the diff with no docstring "
    "or comment explaining intent (not implementation -- the code already shows "
    "implementation), and comments/docstrings elsewhere in the retrieved context that "
    "the diff makes false by changing behavior they describe. Do not require "
    "documentation for private/internal helpers unless the retrieved context shows a "
    "project convention of documenting those too."
)


async def run_security(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(SECURITY_PROMPT, repo_name, diff, context,
                                  model="claude-sonnet-4-6", agent_name="security", run_log=run_log)


async def run_quality(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(QUALITY_PROMPT, repo_name, diff, context,
                                  model="claude-sonnet-4-6", agent_name="quality", run_log=run_log)


async def run_tests(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(TESTS_PROMPT, repo_name, diff, context,
                                  model="claude-sonnet-4-6", agent_name="tests", run_log=run_log)


async def run_docs(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(DOCS_PROMPT, repo_name, diff, context,
                                  model="claude-haiku-4-5-20251001", agent_name="docs", run_log=run_log)
