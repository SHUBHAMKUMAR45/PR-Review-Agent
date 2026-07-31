# ADR-003: Orchestration — asyncio.gather, LangGraph deferred behind an interface

**Status:** Accepted

**Context:** A reference design uses LangGraph for checkpointed, resumable parallel fan-out — valuable when a long-running worker can crash mid-review and needs to resume without restarting. A GitHub Action run is short-lived; if it fails, GitHub's own re-run is the resume mechanism.

**Decision:** The four specialists run via plain `asyncio.gather`. No LangGraph, no checkpoint store, no Redis, in v1. The call site is wrapped behind a narrow `run_review(diff, context) -> Review` function so a LangGraph (or Temporal) implementation can replace the internals later without touching specialist agents or the aggregator.

**Consequences:**
- One fewer dependency, less to explain that isn't earning its complexity under this trigger model.
- If checkpointed resumption or a more complex agent graph (specialists calling each other, not just reporting to the aggregator) becomes necessary, the swap is contained to one module.
- Real tension, not a false one: if the LangGraph line on a resume matters more than architectural minimalism here, that's a legitimate reason to override this ADR — but do it deliberately and say so, don't add it back silently because it "should" be there.

**Alternatives rejected:** LangGraph now — adds a dependency and a set of concepts (StateGraph, Send API, checkpointing) that solve no failure mode this design actually has yet.
