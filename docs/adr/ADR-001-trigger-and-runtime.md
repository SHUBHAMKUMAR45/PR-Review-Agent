# ADR-001: Trigger & Runtime — GitHub Action, not a webhook service

**Status:** Accepted

**Context:** A reference design for this class of system used a FastAPI service receiving GitHub webhooks, queued through Redis/ARQ, running as an always-on process. That requires hosting, a public URL, a registered GitHub App, and infra to keep alive.

**Decision:** Run as a GitHub Action triggered on `pull_request`. The Action checks out the repo, runs the review pipeline as a script, posts the result via the GitHub REST API using the Action's built-in `GITHUB_TOKEN`, and exits.

**Consequences:**
- No server, no hosting cost, no uptime to manage. Any repo adopts it by dropping in a workflow file.
- GitHub's own retry/re-run semantics replace the queue's job-durability role — if a run fails, re-running the Action is the recovery mechanism, not a dead-letter queue.
- Loses cross-PR state without extra work (each run is isolated) and instant reaction (Actions have cold-start and queueing latency GitHub controls, not us).
- If this becomes a hosted product other people install without touching their CI config, revisit — a webhook service is the right shape for that, not for this.

**Alternatives rejected:** FastAPI + webhook + Redis/ARQ — a real, legitimate pattern, wrong shape for a single-repo/portfolio tool. It adds a service to keep running for no functional gain at this scale.
