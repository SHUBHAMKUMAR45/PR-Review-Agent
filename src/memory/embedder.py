# Re-exported under the module path the original design specified
# (memory/embedder.py), backed by the same local model from ADR-006 --
# not duplicated logic, just matching the expected module map.
from src.embeddings import embed

__all__ = ["embed"]
