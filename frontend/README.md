# PR Review Agent — Console (frontend)

Next.js 16 (App Router, Turbopack) dashboard reading the FastAPI backend in `../src/api/app.py`. Not built against Tiger Cloud's continuous aggregates (those don't exist here — see `../docs/adr/ADR-007-persistent-memory-layer.md`); reads the plain-query `economics/` and `reviews` endpoints directly.

## Setup

```bash
npm install
cp .env.local.example .env.local   # NEXT_PUBLIC_API_BASE_URL, defaults to localhost:8000
npm run dev
```

Needs the backend running (`uvicorn src.api.app:app`) with Postgres/Redis up — see the repo root `README.md`.

## Design notes

Dark, high-density "control room" direction, not a generic AI-dashboard look — deliberately avoiding Inter/system fonts and purple gradients per the frontend-design skill's own explicit warnings against those defaults.

- **Typeface:** JetBrains Mono (variable weight, self-hosted in `app/fonts/`), used throughout — headers and data share one typeface, weight axis carries the hierarchy instead of mixing in a second typeface. Chosen over `next/font/google` because Google Fonts isn't reachable from the sandbox this was built in; fetched directly from JetBrains' GitHub repo instead (SIL Open Font License — see that repo for the license text, not duplicated here).
- **Color:** severity-coded (critical/high/medium/low/info each get a distinct hue), not one accent color reused everywhere.
- **No RBAC in the UI**: the `X-Role: admin` header is hardcoded in `app/lib/api.ts`, matching the backend's own honest limitation (`security/rbac.py`'s docstring) — there's no real auth layer to derive a role from yet.

## Verified, not assumed

Screenshots in this repo's outputs were taken by actually running both servers together and driving the app with Playwright — real seeded data, real HTTP round trip, real rendered DOM checked for the actual finding text, file paths, and severity, not just "the build succeeded."

## What's not here

No tests for the frontend itself (no Playwright/Vitest suite committed) — the verification above was a one-time manual pass during the build, not a regression-safe suite. That's a real gap if this frontend keeps changing; noted rather than silently absent.
