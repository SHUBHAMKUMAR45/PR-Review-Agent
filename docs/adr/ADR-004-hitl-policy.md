# ADR-004: HITL — GitHub's native review states, never auto-approve

**Status:** Accepted

**Context:** A reference design routes low-confidence reviews to a custom approval queue with a dashboard. Without a server or persistent DB (ADR-001, ADR-002), there's nowhere to put a queue.

**Decision:** Use GitHub's own review states as the HITL mechanism.
- No CRITICAL finding, confidence ≥ 0.75 → post `COMMENT` (visible, non-blocking).
- Any CRITICAL finding, or confidence < 0.75 → post `REQUEST_CHANGES` (blocking, if branch protection requires review resolution).
- The agent **never** posts `APPROVE`, at any confidence.

Approval is a distinct, higher-stakes action than surfacing a finding. Collapsing that distinction is how "the agent is usually right" quietly turns into "the agent merges PRs." Confidence, however high, isn't a substitute for a human's sign-off.

**Consequences:**
- No dashboard, no queue table, no escalation-rate monitoring to build for v1 — enforcement is whatever branch protection rules the repo already has, or doesn't. That's a repo-config step, not something this code can force. It goes in the setup checklist, not silently assumed.
- The 0.75 threshold is a guess, not a calibrated number — LLM-reported confidence is known to run overconfident. Treat it as provisional until the golden-PR test set (`docs/testing-and-hitl.md`) gives an actual precision/recall curve to pick from.
- Explicitly lost, not silently dropped: fine-grained escalation (paging a human immediately for CRITICAL) and a dispute/feedback loop. Both need persistence this design doesn't have in v1.

**Alternatives rejected:** Custom approval queue + dashboard — needs the DB and server this design deliberately doesn't have in v1.
