# PR Review Agent

A GitHub Action that reviews pull requests with four parallel Claude specialists — security, quality, tests, docs — grounded in a per-PR FAISS+Whoosh retrieval index. No server, no database, no hosting: it runs entirely inside CI.

## What it does

On every `pull_request` event, four Claude calls run in parallel, each focused on one concern, each grounded in retrieved context from the files the diff actually touches — plus their direct import-neighbors, not the whole repo. A deterministic aggregator merges the findings, dedups agreement across agents, and decides whether to post a plain comment or request changes. The agent never approves a PR outright; see [`docs/adr/ADR-004-hitl-policy.md`](./docs/adr/ADR-004-hitl-policy.md) for why.

## Why it's built this way

This is a scoped-down MVP of a larger reference design, cut to three deliberate decisions: a GitHub Action instead of a hosted webhook service, local FAISS+Whoosh instead of a vector database, and a right-sized v1 instead of a 20-phase build. The reasoning for every cut is written down, not just applied silently:

- [`PRD.md`](./PRD.md) — what this does and doesn't do, and why
- [`docs/adr/`](./docs/adr) — six numbered decisions, each with the alternative it rejected
- [`AGENTS.md`](./AGENTS.md) — rules for any coding agent (or human) working in this repo
- [`docs/contracts-and-prompts.md`](./docs/contracts-and-prompts.md) — the `Finding` schema and the four specialist prompts
- [`docs/testing-and-hitl.md`](./docs/testing-and-hitl.md) — the golden PR fixture set and the actual HITL decision table

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in ANTHROPIC_API_KEY for local runs
```

For the Action itself: add `ANTHROPIC_API_KEY` as a repository secret (`Settings → Secrets and variables → Actions`). The workflow uses the built-in `GITHUB_TOKEN` for everything else — no other setup needed. `.github/workflows/pr-review.yml` then runs on the next PR.

## Running locally

```bash
# Review a diff file directly -- no GitHub calls, no retrieval:
python -m src.main --local-diff path/to/some.diff

# Full test suite -- fast, fully mocked, no API key, no cost:
pytest

# Golden-fixture acceptance tests -- real Claude calls, needs a key, costs money:
pytest tests/test_golden_fixtures.py -m llm -v
```

## Status

v1 MVP. 30 unit/wiring tests passing — all mocked, no API calls, no cost. The 5 golden-fixture acceptance tests in `tests/fixtures/` are written and confirmed to collect and skip correctly, but **not yet verified against a real model** — that needs `ANTHROPIC_API_KEY` set and a small amount of real spend to run. Don't trust the confidence threshold, the model routing, or the aggregator's agreement-boost formula as calibrated until those have actually run — they're documented as provisional in `docs/adr/` and `docs/testing-and-hitl.md`, not as settled facts.
