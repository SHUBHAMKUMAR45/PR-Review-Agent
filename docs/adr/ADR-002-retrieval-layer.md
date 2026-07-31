# ADR-002: Retrieval — Scoped FAISS + Whoosh, no vector DB service

**Status:** Accepted

**Context:** A reference design retrieves from a persistently-indexed whole codebase via a hosted vector DB, justified by needing fast ANN search over millions of chunks kept fresh across time. That's solving for a long-running service continuously watching a large codebase — not what ADR-001 describes.

**Decision:** Per run: take the diff's changed files plus their direct import-neighbors, embed just that scoped set, and search it with FAISS (semantic) + Whoosh (lexical), merged by reciprocal rank fusion — the same hybrid-retrieval pattern used in NeuroRAG, applied to a small ephemeral index instead of a persistent knowledge base.

**Consequences:**
- Zero infra, zero recurring cost, nothing to keep in sync — the index is built from the checked-out repo every run and discarded after.
- Rebuild cost scales with the scoped file set, not repo size — fine for typical PRs, will degrade on PRs touching files with very high fan-in (many importers).
- The agent only sees local neighborhood context. It cannot answer "does this contradict a decision made in a module three layers away with no import relationship" — a whole-repo semantic index could. This is a real capability gap, not a rounding error. It's the first place to look if findings start feeling shallow.

**Alternatives rejected:**
- **Tiger Cloud (hosted Postgres + pgvector + pgvectorscale + DiskANN):** real capability, wrong cost/complexity for this trigger model. Requires a vendor account and a connection string in CI secrets for a benefit (whole-repo freshness) this design doesn't need yet.
- **Self-hosted Postgres + pgvector/Timescale:** same capability, no vendor lock-in — genuinely the better v2 option over Tiger Cloud specifically, if/when persistent retrieval is needed. Rejected for v1 only because v1 doesn't need persistence at all, not because it's a worse technology.
