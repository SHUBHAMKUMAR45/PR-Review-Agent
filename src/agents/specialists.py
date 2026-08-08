from src.agents.base import call_specialist
from src.contracts import Finding
from src.observability import RunLog
from src.prompts.registry import get_active
import src.prompts.templates  # noqa: F401 -- import for side effect: registers all prompt versions

# These names are kept so every existing import (orchestrator_langgraph,
# tests) keeps working -- the text itself now lives in
# src/prompts/templates.py, registered and versioned, not defined here.
SECURITY_PROMPT = get_active("security").text
QUALITY_PROMPT = get_active("quality").text
TESTS_PROMPT = get_active("tests").text
DOCS_PROMPT = get_active("docs").text


async def run_security(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(SECURITY_PROMPT, repo_name, diff, context,
                                  model="mistral-large-latest", agent_name="security", run_log=run_log)


async def run_quality(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(QUALITY_PROMPT, repo_name, diff, context,
                                  model="mistral-large-latest", agent_name="quality", run_log=run_log)


async def run_tests(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(TESTS_PROMPT, repo_name, diff, context,
                                  model="mistral-large-latest", agent_name="tests", run_log=run_log)


async def run_docs(repo_name: str, diff: str, context: str, run_log: RunLog) -> list[Finding]:
    return await call_specialist(DOCS_PROMPT, repo_name, diff, context,
                                  model="mistral-small-latest", agent_name="docs", run_log=run_log)
