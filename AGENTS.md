# AGENTS.md

Instructions for any coding agent (Claude Code or otherwise) working in this repo.

## What this is

A GitHub Action that reviews PRs with four parallel LLM specialists (security, quality, tests, docs), grounded in a per-PR FAISS+Whoosh retrieval index, posting a structured review via the GitHub API. No server, no persistent DB, in v1. Read `PRD.md` and `docs/adr/` before changing the shape of anything — most "obvious" simplifications or additions here were already considered and rejected or deferred on purpose; the ADRs say which and why.

## Build & test

- `pip install -r requirements.txt --break-system-packages` (or a venv if you prefer)
- `pytest tests/` — must pass before any commit. TDD is not optional here: write the failing test against the golden PR fixtures in `tests/fixtures/` before writing or changing agent logic. See `docs/testing-and-hitl.md`.
- `python -m src.main --local-diff <path>` runs the pipeline against a local diff file without needing a real PR — for fast iteration.

## Conventions

- No placeholder code, no `# TODO: implement`. If something isn't ready, it doesn't get committed.
- Every `Finding` the agents produce must match the schema in `docs/contracts-and-prompts.md` exactly — extend the schema deliberately (new ADR or explicit sign-off), don't quietly add fields.
- Specialists are stateless functions: `(diff, retrieved_context) -> list[Finding]`. Don't give a specialist a way to call another specialist directly — that's an architecture change (multi-agent-with-delegation), not a bug fix, and it isn't in scope for v1.
- The agent never posts `APPROVE` (ADR-004). If you're tempted to add that as a "convenience" for high-confidence reviews, don't — reopen ADR-004 explicitly instead of routing around it in code.
- Commit frequently, in small units.

## Adding a fifth specialist

1. Write its golden-PR test fixture first (an injected issue only this specialist should catch).
2. Add the prompt to `docs/contracts-and-prompts.md`, following the existing four as a template.
3. Wire it into the `asyncio.gather` call in `src/orchestrator.py` — nowhere else needs to change; that's the point of ADR-003's interface boundary.

## Secrets

`ANTHROPIC_API_KEY` as a repo/Action secret. Never log it, never let it reach a prompt or a posted comment. The masking check in `src/security/masking.py` runs on every outbound string (LLM prompt and GitHub comment) — don't bypass it for "just this one debug print."

## What NOT to build without checking in first

Anything in the PRD's "explicit roadmap" section — whole-repo persistent retrieval, a dashboard, sandboxed test execution, LangGraph. Each was deferred for a stated reason, not forgotten. If you think one is now needed, argue it against the relevant ADR — don't just add it.
