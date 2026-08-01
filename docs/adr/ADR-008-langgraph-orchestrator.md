# ADR-008: LangGraph orchestrator, added alongside the MVP's asyncio.gather

**Status:** Accepted

**Context:** ADR-003 chose plain `asyncio.gather` for the MVP specifically because a short-lived GitHub Action run doesn't need checkpointed resumption — if it fails, GitHub's own re-run is the recovery mechanism. That reasoning holds for the Action trigger model; it was never a claim that LangGraph has no value, only that the MVP didn't need to pay for it yet. `src/core/workflow_engine.py`'s interface existed specifically so this swap wouldn't require touching the specialists or the aggregator.

**Decision:** `src/orchestrator_langgraph/` implements `WorkflowEngine` using LangGraph 1.2 (verified against the actually-installed version, not assumed from training data — its `Send` import path alone has moved since earlier versions, confirmed by a real deprecation warning while building this). It doesn't replace `src/orchestrator.py`; both exist, and something else has to decide which one runs in production — not decided here, see the open question below.

Two deliberate departures from the original design's specifics:

1. **Static parallel edges, not the `Send` API.** `Send` exists for a variable, runtime-decided number of branches (map-reduce over an unknown-length list). This system always has exactly four specialists, known at compile time. Static edges from `START` to each of the four, each converging on `aggregate`, get the same concurrent fan-out with less indirection. `Send` would work too; it wouldn't do anything static edges don't already do here.

2. **Postgres checkpointing, not Redis.** The original rationale was reuse — "the same Redis the queue already uses." There is no Redis-backed queue in this trigger model (ADR-001), so that argument doesn't transfer. The Postgres already provisioned and tested (ADR-007) is the actual equivalent reuse. `langgraph-checkpoint-postgres`'s `AsyncPostgresSaver` confirmed working against the real local instance — a run's state round-trips through a fresh connection, verified in `tests/test_orchestrator_langgraph.py`, not assumed from the package's own docs.

**Consequences:**
- Checkpointed resumption now genuinely exists, for whatever trigger model eventually uses it — mid-review crash recovery without restarting all four specialists.
- Two orchestration paths in the codebase simultaneously is real complexity, not a free upgrade. Someone has to decide whether `main.py` calls `orchestrator.run_review` or `orchestrator_langgraph.LangGraphWorkflowEngine`, and that decision doesn't have a clean answer yet — LangGraph's checkpointing has no payoff under the current stateless-Action trigger, and wiring it into `main.py` without a reason to actually need resumption would be complexity for a resume line, not for a failure mode this system has. Left open, not defaulted silently either way.

**Alternatives rejected:** Temporal — same reasoning as the original ADR-001: heavier operational footprint than anything this project's actual scale has justified yet.
