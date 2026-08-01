from pathlib import Path

import pytest

from src.memory.pg_memory_client import hybrid_search, upsert_file


def _fake_embed(text: str) -> list[float]:
    # 384-dim to match the real schema (all-MiniLM-L6-v2), deterministic
    # and cheap for tests -- same pattern as the FAISS tests use.
    base = [0.0] * 384
    base[len(text) % 384] = 1.0
    base[(ord(text[0]) if text else 0) % 384] = 1.0
    return base


@pytest.mark.asyncio
async def test_upsert_then_search_finds_the_chunk(db_session, tmp_path):
    f = tmp_path / "db.py"
    f.write_text("def run_query(sql):\n    cursor.execute(sql)\n")

    written = await upsert_file(db_session, "acme/repo", f, _fake_embed)
    assert written == 1

    results = await hybrid_search(db_session, "acme/repo", "run_query", _fake_embed("run_query"), k=5)

    assert len(results) == 1
    assert "run_query" in results[0].content
    assert results[0].start_line == 1


@pytest.mark.asyncio
async def test_upsert_is_idempotent_on_unchanged_content(db_session, tmp_path):
    f = tmp_path / "db.py"
    f.write_text("def run_query(sql):\n    cursor.execute(sql)\n")

    first = await upsert_file(db_session, "acme/repo", f, _fake_embed)
    second = await upsert_file(db_session, "acme/repo", f, _fake_embed)

    assert first == 1
    assert second == 0  # unchanged -- freshness tracking skipped the re-embed


@pytest.mark.asyncio
async def test_upsert_re_embeds_when_content_changes(db_session, tmp_path):
    f = tmp_path / "db.py"
    f.write_text("def run_query(sql):\n    cursor.execute(sql)\n")
    await upsert_file(db_session, "acme/repo", f, _fake_embed)

    f.write_text("def run_query(sql):\n    cursor.execute(sql, [])\n")
    written = await upsert_file(db_session, "acme/repo", f, _fake_embed)

    assert written == 1


@pytest.mark.asyncio
async def test_hybrid_search_scoped_to_repo(db_session, tmp_path):
    f = tmp_path / "shared.py"
    f.write_text("def helper():\n    pass\n")
    await upsert_file(db_session, "acme/repo-a", f, _fake_embed)

    results = await hybrid_search(db_session, "acme/repo-b", "helper", _fake_embed("helper"), k=5)

    assert results == []  # repo-b's index is empty; repo-a's chunk must not leak across
