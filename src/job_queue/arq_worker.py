"""
ARQ worker: consumes review jobs enqueued by the webhook ingress.

Verified against arq 0.28.0's actual installed API (create_pool,
RedisSettings, enqueue_job, Worker) rather than assumed -- inspected
directly via `inspect.signature` before writing this, same discipline
as the LangGraph integration (ADR-008).
"""
import os
from pathlib import Path

from arq.connections import RedisSettings

REDIS_SETTINGS = RedisSettings(
    host=os.environ.get("REDIS_HOST", "localhost"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
)


async def review_job(ctx: dict, repo: str, pr_number: int, base_sha: str, head_sha: str) -> dict:
    """The job body an ARQ worker process actually executes."""
    from src.main import review_pr  # deferred import: keeps worker startup light

    owner, name = repo.split("/", 1)
    github_token = os.environ["GITHUB_TOKEN"]
    exit_code = await review_pr(
        Path(os.environ.get("GITHUB_WORKSPACE", ".")), owner, name, pr_number, base_sha, head_sha, github_token,
    )
    return {"repo": repo, "pr_number": pr_number, "exit_code": exit_code}


async def ingest_job(ctx: dict, repo: str, changed_paths: list[str]) -> dict:
    """Keeps persistent memory fresh on push -- see
    docs/adr/ADR-009-ingestion-trigger.md and src/data/ingestion.py."""
    from src.data.ingestion import ingest_changed_files
    from src.database.engine import async_session_factory

    repo_root = Path(os.environ.get("GITHUB_WORKSPACE", "."))
    async with async_session_factory() as session:
        return await ingest_changed_files(session, repo, repo_root, changed_paths)


class WorkerSettings:
    functions = [review_job, ingest_job]
    redis_settings = REDIS_SETTINGS
