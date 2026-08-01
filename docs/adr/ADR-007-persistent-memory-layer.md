# ADR-007: Persistent memory layer — self-hosted Postgres + pgvector, not Tiger Cloud

**Status:** Accepted

**Context:** The original reference design's memory layer (`memory/tiger_client.py`) assumes a hosted Tiger Cloud account: a real signup, a connection string, billing after the trial credit. No such account exists, and creating one requires a human with an email address and (per Tiger's own signup flow) a password — not something achievable from an agent's sandbox.

**Decision:** Same schema shape, same hybrid vector+FTS retrieval approach, running against self-hosted Postgres 16 + the `vector` extension (pgvector 0.6.0, via `apt-get install postgresql-16-pgvector`). Verified working in this environment: `CREATE EXTENSION vector`, HNSW index, cosine similarity search, all confirmed against a real local instance, not assumed.

**Consequences:**
- No vendor account, no signup flow, no trial-credit clock. Free to run locally; for production this still needs an actual reachable Postgres instance (Railway, Supabase, Neon, or Tiger Cloud itself) with a connection string as a secret — same shape of requirement as `ANTHROPIC_API_KEY` already has, just not solvable from inside this session.
- **pgvectorscale's DiskANN is not available** — that's Timescale's own extension, same account problem as Tiger Cloud itself. Using pgvector core's HNSW index instead: no training step needed, good recall, but keeps its whole graph in RAM. Fine at this project's actual scale (thousands of chunks, not the original design's "millions of code chunks" framing); if that framing ever becomes real, DiskANN's disk-resident index is the reason to reconsider.
- **TimescaleDB itself is not available** either (same reason) — `agent_events` is a plain indexed table, not a real hypertable. Correct, but not auto-partitioned or auto-compressed by time chunk. At current scale this doesn't matter; flagged so it isn't quietly assumed solved.
- This reopens a question ADR-002 deliberately closed for the MVP: persistent, whole-repo memory needs something to keep it fresh over time (`repo_file_index.last_indexed_at` exists, but nothing calls `upsert_file` on a schedule or on push). That's a trigger-model question, not a database question — see the open note in `src/memory/pg_memory_client.py`'s docstring. Not resolved by this ADR.

**Alternatives rejected:** Actually signing up for Tiger Cloud — not rejected on technical merit, rejected because it requires a human to do it. If you create an account and hand over a connection string, swapping `DATABASE_URL` is the only change needed; nothing else in this layer is Tiger-specific enough to block that.
