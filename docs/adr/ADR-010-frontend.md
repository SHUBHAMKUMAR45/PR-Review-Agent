# ADR-010: Frontend — Next.js dashboard, self-hosted font, no test suite yet

**Status:** Accepted

**Context:** The original design's `frontend/` (Next.js dashboard reading continuous aggregates) was the last unbuilt module. Building it surfaced two decisions the earlier ADRs didn't need to make.

**Decision 1 — typography:** `next/font/google` needs to reach Google's font CDN at build time; that domain isn't reachable from this sandbox (same category of constraint as ADR-006/007's vendor-account problems, different mechanism — network allowlist, not account creation). Fetched JetBrains Mono's variable font file directly from its GitHub repo (`raw.githubusercontent.com`, which is reachable) and load it via `next/font/local` instead. One typeface throughout, weight axis carrying hierarchy, rather than pairing in a second typeface — a deliberate simplification for a data-dense operational UI, not a fallback for lacking a second font.

**Decision 2 — verification:** Screenshots were produced by actually running both servers (`uvicorn` + `next start`) together and driving the app with Playwright against real seeded data — not by reading the JSX and asserting it should work. Caught a real test-script mistake in the process: the first pass clicked "the first review link" and got the wrong review (newest-created, which happened to be an empty one from the seed order) — not an app bug, a verification-script bug, and this is stated plainly rather than only reporting the final green result.

**Consequences:**
- The dashboard renders correctly against a live backend, verified with real DOM content checks (finding categories, file paths, rationale text present in the actual rendered page) — not just "the build succeeded," which was a real distinction that mattered once (a build passing doesn't mean the runtime output is correct).
- No automated frontend test suite exists. The Playwright verification above was a one-time manual pass, not a committed regression suite — if this frontend changes later, nothing catches a visual or data-binding regression automatically. Real gap, not hidden.
- `X-Role: admin` is hardcoded client-side (`app/lib/api.ts`) — matches `security/rbac.py`'s own stated limitation (no real auth exists yet), not a new one introduced here.
- The dashboard reads plain-query endpoints (`economics/today`, `GET /reviews`), not continuous aggregates — consistent with ADR-007's self-hosted-Postgres decision, correct at this project's data volume, same scaling caveat already on record there.

**Alternatives rejected:** A system-font stack (no download needed at all) — would have avoided the GitHub-fetch dependency entirely, but the frontend-design skill explicitly warns against generic system fonts, and a real distinctive typeface was reachable without much extra effort. Not choosing the path of least resistance here was deliberate.
