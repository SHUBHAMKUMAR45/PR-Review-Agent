"""
Resolves the gap flagged since ADR-007: persistent memory needs
something to call upsert_file, and a stateless per-PR Action trigger
(ADR-001) doesn't have a natural "keep the index fresh" moment on its
own.

The answer used here: GitHub already sends a `push` webhook for every
commit landed on any branch -- the same ingress that handles
`pull_request` events (api/app.py) can handle `push` too, using
infrastructure that already exists (HMAC validation, ARQ queue) instead
of a new scheduled-job mechanism. This module is the actual ingestion
logic the resulting ingest_job (job_queue/arq_worker.py) calls.
"""
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from src.embeddings import embed
from src.memory.pg_memory_client import upsert_file


async def ingest_changed_files(session: AsyncSession, repo: str, repo_root: Path, changed_paths: list[str]) -> dict:
    """Upserts each changed file into the persistent memory store.
    Returns a summary, not just a side effect -- so the caller (and its
    logs) can see what actually happened without a separate query."""
    total_chunks = 0
    files_reembedded = 0
    files_unchanged = 0
    files_missing = 0

    for rel_path in changed_paths:
        full_path = repo_root / rel_path
        if not full_path.exists() or full_path.suffix != ".py":
            files_missing += 1
            continue
        written = await upsert_file(session, repo, full_path, embed)
        if written > 0:
            files_reembedded += 1
            total_chunks += written
        else:
            files_unchanged += 1

    return {
        "repo": repo,
        "files_reembedded": files_reembedded,
        "files_unchanged": files_unchanged,
        "files_missing_or_skipped": files_missing,
        "total_chunks_written": total_chunks,
    }
