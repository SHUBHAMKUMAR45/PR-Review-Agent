from pathlib import Path
from unittest.mock import patch

import pytest

from src.data.ingestion import ingest_changed_files


def _fake_embed(text: str) -> list[float]:
    base = [0.0] * 384
    base[len(text) % 384] = 1.0
    return base


@pytest.mark.asyncio
@patch("src.data.ingestion.embed", side_effect=_fake_embed)
async def test_ingest_changed_files_upserts_python_files_only(mock_embed, db_session, tmp_path):
    (tmp_path / "app.py").write_text("def handler():\n    return 1\n")
    (tmp_path / "README.md").write_text("# not python, should be skipped")

    summary = await ingest_changed_files(db_session, "acme/repo", tmp_path, ["app.py", "README.md"])

    assert summary["files_reembedded"] == 1
    assert summary["files_missing_or_skipped"] == 1
    assert summary["total_chunks_written"] >= 1


@pytest.mark.asyncio
@patch("src.data.ingestion.embed", side_effect=_fake_embed)
async def test_ingest_skips_nonexistent_files_without_crashing(mock_embed, db_session, tmp_path):
    summary = await ingest_changed_files(db_session, "acme/repo", tmp_path, ["does_not_exist.py"])

    assert summary["files_missing_or_skipped"] == 1
    assert summary["total_chunks_written"] == 0


@pytest.mark.asyncio
@patch("src.data.ingestion.embed", side_effect=_fake_embed)
async def test_ingest_is_idempotent_on_second_call_with_unchanged_content(mock_embed, db_session, tmp_path):
    (tmp_path / "app.py").write_text("def handler():\n    return 1\n")

    first = await ingest_changed_files(db_session, "acme/repo", tmp_path, ["app.py"])
    second = await ingest_changed_files(db_session, "acme/repo", tmp_path, ["app.py"])

    assert first["files_reembedded"] == 1
    assert second["files_unchanged"] == 1
    assert second["files_reembedded"] == 0
