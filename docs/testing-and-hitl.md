# Testing Guidelines & HITL Gates

## TDD discipline for this repo

Write the failing test first, same as everywhere else:
1. Create a golden PR fixture — a small diff plus the files it touches — with a known, deliberately injected issue.
2. Write the test asserting the relevant specialist returns a `Finding` matching that issue (right `category`, right file/line — not just "returns something").
3. Only then write or adjust the prompt or retrieval logic to make it pass.

## Golden PR fixture set (minimum for v1)

| Fixture | Injected issue | Should be caught by |
|---|---|---|
| `sql-injection-diff` | String-formatted SQL query built from request input | security, CRITICAL |
| `missing-test-diff` | New function with an error-path branch and no test touching it | tests, MEDIUM+ |
| `stale-docstring-diff` | Changes a function's return type; docstring still describes the old one | docs, MEDIUM |
| `off-by-one-diff` | Loop bound bug that fails on an empty/boundary input | quality, HIGH |
| `clean-diff` | A genuinely fine, well-tested, well-documented change | nothing above LOW from any agent |

`clean-diff` matters as much as the rest. A system only ever tested on "here's a bug, did you find it" never proves it can stay quiet on good code. False-positive rate on `clean-diff` is a real metric — report it, don't skip it.

## What "green" means

- All five fixtures produce the expected finding (or absence of one) at the expected severity, run against the actual LLM calls — mocking the LLM in this suite defeats the point of the suite.
- Record actual `confidence` values across a few runs of each fixture (the model isn't deterministic at temperature > 0). This is the first real data point for whether ADR-004's 0.75 threshold is in a sane range — not a guess anymore, once you have it.

## HITL gate — the actual decision table

| Condition | Action | Who has to look at it |
|---|---|---|
| No CRITICAL, confidence ≥ 0.75 | `COMMENT` | Optional — reviewer sees it inline, PR isn't blocked |
| Any CRITICAL finding | `REQUEST_CHANGES` | Required, if branch protection enforces review resolution |
| No CRITICAL, confidence < 0.75 | `REQUEST_CHANGES` | Required — low confidence defaults to "make a human look," not "stay quiet" |
| Agent errors out (LLM call fails, tool-use parse fails) | No review posted; job fails loudly in Actions | You, via the Actions tab — this should never fail silently |

**This table only has teeth if the repo's branch protection actually requires review resolution before merge.** That's a repo settings change, not something this code can enforce. Put it in the setup checklist; don't assume it's on.

## Dispute / feedback loop (deferred, noted so it isn't lost)

A reference design's dispute-and-relearn loop needs persistent storage to do safely — a minimum evidence threshold before acting on feedback, so a few noisy disputes don't silently retrain a prompt. Out of scope until there's a DB again; see the PRD roadmap.
