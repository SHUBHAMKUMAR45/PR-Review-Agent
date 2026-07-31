from src.retrieval.indexing import Chunk, build_faiss_index, build_whoosh_index
from src.retrieval.hybrid import reciprocal_rank_fusion, retrieve


def _fake_embed(text: str) -> list[float]:
    return [len(text) % 10, (ord(text[0]) if text else 0) % 10]


def test_rrf_keeps_keyword_only_hits_not_just_faiss_hits():
    chunks = [
        Chunk(file_path="a.py", start_line=1, content="alpha"),
        Chunk(file_path="b.py", start_line=1, content="beta"),
        Chunk(file_path="c.py", start_line=1, content="gamma"),
    ]
    faiss_ranked = [chunks[0], chunks[1]]
    whoosh_ranked = [("a.py", 1), ("c.py", 1)]

    merged = reciprocal_rank_fusion(chunks, faiss_ranked, whoosh_ranked)

    assert merged[0].file_path == "a.py"
    assert {c.file_path for c in merged} == {"a.py", "b.py", "c.py"}


def test_retrieve_end_to_end():
    chunks = [
        Chunk(file_path="db.py", start_line=1, content="def run_query(sql): cursor.execute(sql)"),
        Chunk(file_path="utils.py", start_line=1, content="def format_date(d): return d.isoformat()"),
    ]
    faiss_index, _ = build_faiss_index(chunks, _fake_embed)
    whoosh_ix = build_whoosh_index(chunks)

    results = retrieve("run_query", _fake_embed, faiss_index, whoosh_ix, chunks, k=2)

    assert any(c.file_path == "db.py" for c in results)
