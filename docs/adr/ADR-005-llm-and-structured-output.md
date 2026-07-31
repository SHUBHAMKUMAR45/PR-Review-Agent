# ADR-005: LLM & Structured Output — Claude tool-use, forced schema

**Status:** Accepted

**Context:** Findings need to be structured data (agent_type, severity, file, line, confidence, rationale) the aggregator can operate on deterministically, not prose it has to parse.

**Decision:** Claude (Anthropic API), called with a forced tool-use call whose input schema is the `Finding` list — the same pattern already proven in the GrowEasy CSV importer's structured extraction. Model split: Sonnet for security/quality (higher-stakes, needs judgment), Haiku considered for docs (cheaper, lower-stakes pattern matching) — treat this split as a hypothesis to check against the cost target in the PRD, not a settled fact.

**Consequences:**
- Deterministic parsing — no regex-scraping JSON out of prose, no "the model added a preamble before the JSON" failure mode.
- Model-routing by agent adds a small amount of config surface (which model per agent), worth it only if the cost/quality tradeoff is actually measured against the golden PR set, not assumed from priors.

**Alternatives rejected:** Plain prompted JSON mode without tool-use (more fragile parsing); a non-Anthropic provider (no stated reason to prefer one here, and Claude tool-use is a pattern already shipped once).
