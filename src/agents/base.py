import os
import time

from mistralai.client import Mistral
from pydantic import BaseModel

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
_client = Mistral(
    api_key=os.environ.get("MISTRAL_API_KEY", ""),
    server_url=os.environ.get("MISTRAL_API_URL", None)
)


class FindingsContainer(BaseModel):
    findings: list[Finding]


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
    model = os.environ.get("MISTRAL_MODEL", model)
    system = SHARED_PREAMBLE.format(repo_name=repo_name) + "\n\n" + system_suffix
    start = time.monotonic()
    chat_response = await _client.chat.parse_async(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": f"DIFF:\n{diff}\n\nRETRIEVED CONTEXT:\n{context}"}
        ],
        response_format=FindingsContainer,
    )
    latency_ms = int((time.monotonic() - start) * 1000)
    if run_log is not None and chat_response.usage is not None:
        run_log.record(
            agent_name, model,
            chat_response.usage.prompt_tokens,
            chat_response.usage.completion_tokens,
            latency_ms
        )

    # No try/except around this by design: a parsed response that is None
    # is a hard failure for this specialist, per PRD FR6 / testing-and-hitl.md
    # ("fails loudly", never a silent best-guess prose review).
    container = chat_response.choices[0].message.parsed
    if container is None:
        raise ValueError("Failed to parse findings from Mistral response.")
    return container.findings
