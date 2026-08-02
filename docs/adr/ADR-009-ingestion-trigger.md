# ADR-009: Ingestion trigger — reuse the webhook ingress for `push` events

**Status:** Accepted

**Context:** ADR-007's persistent memory layer has no trigger of its own — `upsert_file` existed but nothing called it. This is a real, standing gap flagged (not silently resolved) since that ADR: a stateless per-PR Action trigger (ADR-001) has no natural "keep the whole-repo index fresh" moment, since it only ever sees one PR's diff at a time, not the state of the repo as a whole over time.

**Decision:** GitHub sends a `push` webhook for every commit landed on any branch — not just PR branches. The same ingress (`api/app.py`) that already handles `pull_request` events now also handles `push`, using infrastructure that already exists (HMAC validation, idempotency, the ARQ queue) rather than introducing a separate scheduled-job mechanism. A `push` event enqueues `ingest_job` instead of `review_job`; `ingest_job` calls `src/data/ingestion.py`'s `ingest_changed_files`, which upserts each changed `.py` file into `code_chunks`.

**Consequences:**
- No new infrastructure — one ingress, two event types, two job types on the same queue.
- Requires the repo to actually configure the GitHub App/webhook to send `push` events, not just `pull_request` — a setup-checklist item, same category as branch protection rules already are for ADR-004's HITL gate.
- Only reacts to pushes on branches GitHub actually sends events for (depends on the webhook's configured event scope) — a repo with pushes only on feature branches that never trigger this event type would have a stale index. Not solved here; a fallback periodic full reindex is the natural next step if this proves insufficient, not built because there's no evidence yet that it's needed.
- This is still a *different* trigger model living alongside the MVP's stateless-Action-only design (ADR-001) — the FastAPI service (`api/app.py`, `job_queue/`) now does real, standing work (ingestion) that a GitHub Action alone can't do continuously. Whether both the Action AND this service need to run in production, or whether this replaces the Action entirely, is not decided here — same category of open question as ADR-008 left for orchestrator choice.

**Alternatives rejected:** A cron-scheduled full reindex — simpler to reason about, but re-embeds unchanged files it has no way to know are unchanged without first checking (this design uses `repo_file_index.content_hash` for exactly that, but a blind scheduled job would need the same check anyway, at which point it's not simpler, just slower to notice changes).
