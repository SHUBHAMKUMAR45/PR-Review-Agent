from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from whoosh import fields
from whoosh.filedb.filestore import RamStorage
from whoosh.index import Index

CHUNK_LINES = 40


@dataclass
class Chunk:
    file_path: str
    start_line: int
    content: str


def chunk_file(path: Path, chunk_lines: int = CHUNK_LINES) -> list[Chunk]:
    lines = path.read_text().splitlines()
    chunks = []
    for i in range(0, len(lines), chunk_lines):
        block = "\n".join(lines[i:i + chunk_lines])
        if block.strip():
            chunks.append(Chunk(file_path=str(path), start_line=i + 1, content=block))
    return chunks


def build_faiss_index(chunks: list[Chunk], embed_fn) -> tuple[faiss.Index, list[Chunk]]:
    if not chunks:
        return faiss.IndexFlatIP(1), []
    vectors = np.array([embed_fn(c.content) for c in chunks], dtype="float32")
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index, chunks


WHOOSH_SCHEMA = fields.Schema(
    doc_id=fields.ID(stored=True, unique=True),
    file_path=fields.STORED,
    start_line=fields.STORED,
    content=fields.TEXT(stored=True),
)


def build_whoosh_index(chunks: list[Chunk]) -> Index:
    storage = RamStorage()
    ix = storage.create_index(WHOOSH_SCHEMA)
    writer = ix.writer()
    for i, c in enumerate(chunks):
        writer.add_document(doc_id=str(i), file_path=c.file_path, start_line=c.start_line, content=c.content)
    writer.commit()
    return ix
