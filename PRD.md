# PR Review Agent — Product Requirements Document (v1 / MVP)

**Status:** Draft v1 — scoped down from a 20-phase/23-module reference design after three decisions: GitHub Action (no server), FAISS+Whoosh retrieval (no vector DB service), MVP-first with an explicit roadmap for the rest.

## Problem

Human review time on a PR is scarce and unevenly applied — the same issue gets caught on Monday and missed on Friday because attention, not skill, is the bottleneck. This agent automates the mechanical part of review (known security patterns, obvious logic errors, missing tests, stale docs) so a human reviewer's judgment goes to what actually needs it.

**Assumed secondary goal:** this doubles as a portfolio artifact for AI/ML and agentic-AI interviews. That means every architecture choice has to be defensible under questioning, not just functional — flagged explicitly wherever a choice trades "impressive" for "correct," and vice versa.

## Non-goals (v1)

- Not a replacement for human sign-off. The agent never auto-merges or auto-approves (see ADR-004).
- Not a whole-repo, always-on watcher. v1 runs per-PR, stateless, inside CI.
- Not a dashboard product. No persistent DB, no UI, in v1.
- Not a code-execution sandbox. v1 agents read diffs and retrieved context; they don't run the PR's code. A "tests" agent that actually executes the suite is a v2 item — it needs the sandboxing the reference design called for, which is real, unfinished work, not a corner quietly cut.

## Users

- Primary: repos you maintain or open PRs against, via a reusable GitHub Action.
- Secondary: interviewers/recruiters reading the repo or a demo.

## Functional requirements

**FR1 — Trigger.** GitHub Action on `pull_request: [opened, synchronize]`. No inbound webhook, no server. See ADR-001.

**FR2 — Retrieval.** Per run: identify changed files, pull them plus their direct import-neighbors (one hop) from the checked-out repo. Build a FAISS index (semantic) and a Whoosh index (lexical) over just that scoped set, hybrid-merge by reciprocal rank fusion, per specialist query. Rebuilt every run, nothing persisted between runs in v1. See ADR-002.

**FR3 — Specialists.** Four parallel LLM calls — security, quality, tests, docs — each grounded in retrieved context, each returning `list[Finding]` per the schema in `docs/contracts-and-prompts.md`.

**FR4 — Aggregation.** Merge all findings, dedup same file+line findings across agents (keep highest severity, boost confidence on agreement, merge rationale), compute `overall_confidence` and `has_critical`.

**FR5 — HITL gate & posting.** No CRITICAL and confidence ≥ threshold → post as GitHub review, event `COMMENT`. Any CRITICAL, or confidence below threshold → event `REQUEST_CHANGES`. The agent never posts `APPROVE`, at any confidence. See ADR-004. Re-runs on the same PR update the existing bot review (matched by a hidden HTML-comment marker) instead of posting a duplicate.

**FR6 — Observability.** Every run emits structured JSONL (one line per LLM call: agent, tokens, cost, latency, confidence) to the job log and as a workflow artifact. The posted review's footer shows total cost and wall time for that run. No cross-run persistence in v1.

## Non-functional requirements

- Cost target: < $0.10 per review for a < 400-line diff.
- Latency target: < 60s from trigger to posted review for a typical PR.
- No secrets in logs or posted comments — anything matching common API-key/token patterns gets masked before it can reach an LLM prompt or a GitHub comment.

## Explicit roadmap (deferred, not forgotten)

- **Whole-repo persistent retrieval** — reopens the vector-DB-service question (Tiger Cloud vs. self-hosted pgvector vs. staying with FAISS behind a cache). Genuinely undecided; revisit only if scoped retrieval proves insufficient in practice, not on a schedule.
- **Cross-run cost/drift dashboard** — needs a real DB. This is where the reference design's Postgres/Timescale layer becomes relevant again, once there's more than one run's worth of data worth aggregating.
- **Sandboxed test execution** for a "tests" agent that runs the suite instead of reading it.
- **LangGraph orchestration**, if the resume story needs it. The orchestrator sits behind a narrow interface specifically so this swap doesn't touch agent code. See ADR-003.
- **Dispute/feedback loop** — needs persistence to do safely (minimum evidence threshold before acting on feedback). Out of scope until there's a DB again.

## Success criteria

- Runs clean on the 5 golden PR fixtures in `docs/testing-and-hitl.md` with a stated recall/false-positive number, not "it seemed to work."
- Every ADR's rejected alternative can be explained, from memory, in an interview — including why it lost.
