"""
Persistent, whole-repo memory client backed by Postgres + pgvector.

Named for what it actually is, not for a vendor product: this is NOT
Tiger Cloud -- no account exists for that (see
docs/adr/ADR-007-persistent-memory-layer.md). Same schema shape and
hybrid vector+FTS retrieval approach the original design specified for
its tiger_client.py, running against self-hosted Postgres instead.

Unlike src/retrieval/ (the MVP's per-PR, rebuilt-every-run FAISS+Whoosh
index), this one persists across runs and only re-embeds files whose
content actually changed (repo_file_index tracks that). It needs
something to call upsert_file periodically or on push -- see the
ingestion-trigger gap noted in the ADR; this client doesn't solve that
by itself.
"""
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.retrieval.indexing import chunk_file


@dataclass
class RetrievedChunk:
    file_path: str
    start_line: int
    content: str
    score: float


async def upsert_file(session: AsyncSession, repo: str, path: Path, embed_fn: Callable[[str], list[float]]) -> int:
    """Chunk, embed, and upsert one file. Returns chunks written (0 if unchanged since last index)."""
    content_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    existing = await session.execute(
        text("SELECT content_hash FROM repo_file_index WHERE repo = :repo AND path = :path"),
        {"repo": repo, "path": str(path)},
    )
    row = existing.fetchone()
    if row is not None and row[0] == content_hash:
        return 0

    chunks = chunk_file(path)
    for idx, c in enumerate(chunks):
        vec = embed_fn(c.content)
        await session.execute(
            text("""
                INSERT INTO code_chunks (repo, path, chunk_index, start_line, content, embedding, token_count)
                VALUES (:repo, :path, :chunk_index, :start_line, :content, :embedding, :token_count)
                ON CONFLICT (repo, path, chunk_index)
                DO UPDATE SET start_line = EXCLUDED.start_line, content = EXCLUDED.content,
                              embedding = EXCLUDED.embedding, token_count = EXCLUDED.token_count,
                              updated_at = now()
            """),
            {
                "repo": repo, "path": str(path), "chunk_index": idx, "start_line": c.start_line,
                "content": c.content, "embedding": str(vec), "token_count": len(c.content.split()),
            },
        )
    await session.execute(
        text("""
            INSERT INTO repo_file_index (repo, path, content_hash, last_indexed_at)
            VALUES (:repo, :path, :hash, now())
            ON CONFLICT (repo, path) DO UPDATE SET content_hash = EXCLUDED.content_hash, last_indexed_at = now()
        """),
        {"repo": repo, "path": str(path), "hash": content_hash},
    )
    await session.commit()
    return len(chunks)


async def hybrid_search(
    session: AsyncSession, repo: str, query_text: str, query_vec: list[float], k: int = 8,
) -> list[RetrievedChunk]:
    """pgvector cosine search + Postgres full-text search, merged by reciprocal rank fusion --
    same fusion math as retrieval/hybrid.py, one SQL round trip per lane instead of two in-memory indices."""
    vector_rows = (await session.execute(
        text("""
            SELECT path, start_line, content, 1 - (embedding <=> :qvec) AS score
            FROM code_chunks WHERE repo = :repo
            ORDER BY embedding <=> :qvec LIMIT :k
        """),
        {"repo": repo, "qvec": str(query_vec), "k": k},
    )).fetchall()

    fts_rows = (await session.execute(
        text("""
            SELECT path, start_line, content, ts_rank(content_tsv, plainto_tsquery('english', :q)) AS score
            FROM code_chunks WHERE repo = :repo AND content_tsv @@ plainto_tsquery('english', :q)
            ORDER BY score DESC LIMIT :k
        """),
        {"repo": repo, "q": query_text, "k": k},
    )).fetchall()

    rrf_k = 60
    scores: dict[tuple[str, int], float] = {}
    lookup: dict[tuple[str, int], str] = {}
    for rank, row in enumerate(vector_rows):
        key = (row.path, row.start_line)
        lookup[key] = row.content
        scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank + 1)
    for rank, row in enumerate(fts_rows):
        key = (row.path, row.start_line)
        lookup[key] = row.content
        scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank + 1)

    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]
    return [
        RetrievedChunk(file_path=key[0], start_line=key[1], content=lookup[key], score=score)
        for key, score in ordered
    ]
