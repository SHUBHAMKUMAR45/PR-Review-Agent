# ADR-006: Embeddings — local sentence-transformers, not a second API vendor

**Status:** Accepted (decided during implementation, not in the original plan)

**Context:** `build_faiss_index` needs a real `embed_fn` in production. ADR-005 chose Claude specifically to avoid multi-vendor complexity, but Anthropic doesn't offer a first-party embeddings endpoint — this gap wasn't caught until writing `main.py` and asking "embed_fn is injectable for tests, but what calls it for real?"

**Decision:** `sentence-transformers/all-MiniLM-L6-v2`, loaded lazily and run locally in-process. No API call, no second key.

**Consequences:**
- No new vendor, no new secret to manage in CI, works offline.
- Real cost, not a free lunch: ~80MB of model weights plus a `torch` dependency added to the install. This will measurably slow down GitHub Action cold starts compared to everything else in this project, which was otherwise a light install. Not benchmarked yet — do that before assuming it's fine.
- Retrieval quality is whatever a small general-purpose sentence embedding model gives you on code — it is not code-specialized. If retrieval quality turns out to be the actual bottleneck (as opposed to scope, ADR-002's already-known gap), this is the second place to look, not the first.

**Alternatives rejected:** Voyage AI (Anthropic's own recommended embeddings partner) or OpenAI embeddings — both a lighter install and faster cold start, traded for a second API key and per-call cost. Not rejected permanently — worth revisiting specifically if cold-start time turns out to matter more than install simplicity.
