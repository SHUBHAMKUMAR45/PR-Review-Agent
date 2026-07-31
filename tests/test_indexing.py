from src.retrieval.indexing import chunk_file, build_faiss_index, build_whoosh_index, Chunk


def _fake_embed(text: str) -> list[float]:
    return [len(text) % 10, (ord(text[0]) if text else 0) % 10]


def test_chunk_file_splits_by_line_count(tmp_path):
    f = tmp_path / "sample.py"
    f.write_text("\n".join(f"line {i}" for i in range(100)))
    chunks = chunk_file(f, chunk_lines=40)
    assert len(chunks) == 3
    assert chunks[0].start_line == 1
    assert chunks[1].start_line == 41


def test_build_faiss_index_returns_searchable_index():
    chunks = [Chunk(file_path="a.py", start_line=1, content="hello world")]
    index, returned_chunks = build_faiss_index(chunks, _fake_embed)
    assert index.ntotal == 1
    assert returned_chunks == chunks


def test_build_whoosh_index_finds_keyword():
    chunks = [Chunk(file_path="a.py", start_line=1, content="def charge_customer(): pass")]
    ix = build_whoosh_index(chunks)
    from whoosh.qparser import QueryParser
    with ix.searcher() as searcher:
        results = searcher.search(QueryParser("content", ix.schema).parse("charge_customer"))
        assert len(results) == 1
