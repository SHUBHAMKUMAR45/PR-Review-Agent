import faiss
import numpy as np
from whoosh.index import Index
from whoosh.qparser import QueryParser

from src.retrieval.indexing import Chunk


def faiss_search(index: faiss.Index, chunks: list[Chunk], query_vec: list[float], k: int) -> list[Chunk]:
    if not chunks:
        return []
    q = np.array([query_vec], dtype="float32")
    faiss.normalize_L2(q)
    _, ids = index.search(q, min(k, len(chunks)))
    return [chunks[i] for i in ids[0] if i != -1]


def whoosh_search(ix: Index, query_text: str, k: int) -> list[tuple[str, int]]:
    with ix.searcher() as searcher:
        parser = QueryParser("content", ix.schema)
        results = searcher.search(parser.parse(query_text), limit=k)
        return [(r["file_path"], r["start_line"]) for r in results]


def reciprocal_rank_fusion(
    all_chunks: list[Chunk],
    faiss_ranked: list[Chunk],
    whoosh_ranked: list[tuple[str, int]],
    k: int = 60,
) -> list[Chunk]:
    # Lookup built from ALL chunks, not just the FAISS hits -- a chunk found
    # only by keyword search must still be resolvable, or it silently drops.
    lookup = {(c.file_path, c.start_line): c for c in all_chunks}
    scores: dict[tuple[str, int], float] = {}
    for rank, c in enumerate(faiss_ranked):
        key = (c.file_path, c.start_line)
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
    for rank, key in enumerate(whoosh_ranked):
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    return [lookup[key] for key, _ in ordered if key in lookup]


def retrieve(
    query_text: str, embed_fn, faiss_index: faiss.Index, whoosh_ix: Index,
    all_chunks: list[Chunk], k: int = 8,
) -> list[Chunk]:
    query_vec = embed_fn(query_text)
    faiss_hits = faiss_search(faiss_index, all_chunks, query_vec, k=k)
    whoosh_hits = whoosh_search(whoosh_ix, query_text, k=k)
    return reciprocal_rank_fusion(all_chunks, faiss_hits, whoosh_hits)[:k]
