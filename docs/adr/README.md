# Architecture Decision Records

| ADR | Decision | Status |
|---|---|---|
| [001](./ADR-001-trigger-and-runtime.md) | GitHub Action, not a webhook service | Accepted |
| [002](./ADR-002-retrieval-layer.md) | Scoped FAISS + Whoosh, no vector DB service | Accepted |
| [003](./ADR-003-orchestration.md) | asyncio.gather, LangGraph deferred behind an interface | Accepted |
| [004](./ADR-004-hitl-policy.md) | GitHub native review states, never auto-approve | Accepted |
| [005](./ADR-005-llm-and-structured-output.md) | Claude tool-use, forced schema | Accepted |
| [006](./ADR-006-embeddings.md) | Local sentence-transformers, not a second API vendor | Accepted (found during implementation) |
| [007](./ADR-007-persistent-memory-layer.md) | Self-hosted Postgres+pgvector, not Tiger Cloud | Accepted |
| [008](./ADR-008-langgraph-orchestrator.md) | LangGraph orchestrator added alongside asyncio.gather | Accepted (open question on which runs in production) |
| [009](./ADR-009-ingestion-trigger.md) | Reuse the webhook ingress for push events (ingestion trigger) | Accepted |
| [010](./ADR-010-frontend.md) | Next.js dashboard: self-hosted font, verification approach | Accepted |

Each ADR names what it rejected and why. If a "why didn't you just—" question comes up in an interview, the answer is in here — read the rejected-alternatives section before improvising one.
