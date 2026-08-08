from src.agents.base import call_specialist
from src.agents.specialists import DOCS_PROMPT, QUALITY_PROMPT, SECURITY_PROMPT, TESTS_PROMPT
from src.observability import RunLog
from src.orchestrator_langgraph.state import ReviewState


async def _run_and_capture(state: ReviewState, prompt: str, model: str, agent_name: str) -> dict:
    run_log = RunLog()
    findings = await call_specialist(
        prompt, state["repo_name"], state["diff"], state["context"],
        model=model, agent_name=agent_name, run_log=run_log,
    )
    return {"findings": findings, "events": run_log.events}


async def security_node(state: ReviewState) -> dict:
    return await _run_and_capture(state, SECURITY_PROMPT, "mistral-large-latest", "security")


async def quality_node(state: ReviewState) -> dict:
    return await _run_and_capture(state, QUALITY_PROMPT, "mistral-large-latest", "quality")


async def tests_node(state: ReviewState) -> dict:
    return await _run_and_capture(state, TESTS_PROMPT, "mistral-large-latest", "tests")


async def docs_node(state: ReviewState) -> dict:
    return await _run_and_capture(state, DOCS_PROMPT, "mistral-small-latest", "docs")


async def aggregate_node(state: ReviewState) -> dict:
    from src.aggregator import aggregate
    return {"review": aggregate(state["findings"])}
