from functools import lru_cache

# Local, no-API-key embedding model -- chosen specifically to avoid adding a
# second vendor/API key beyond Anthropic (ADR-005) just for retrieval.
# See docs/adr/ADR-006-embeddings.md for the real tradeoff this makes
# (install size / cold-start time vs. a second API vendor).
_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _get_model():
    from sentence_transformers import SentenceTransformer  # lazy: don't force this import (or torch) at module load
    return SentenceTransformer(_MODEL_NAME)


def embed(text: str) -> list[float]:
    model = _get_model()
    return model.encode(text, normalize_embeddings=True).tolist()
