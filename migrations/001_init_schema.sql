-- Real Postgres + pgvector, not TimescaleDB/Tiger Cloud -- see
-- docs/adr/ADR-007-persistent-memory-layer.md for why, and what's lost
-- (real hypertables/continuous aggregates aren't available outside
-- Timescale's own extension, which isn't installable here).
--
-- Embedding dimension is 384 (sentence-transformers/all-MiniLM-L6-v2,
-- ADR-006), not 256 -- this schema was never wired to OpenAI embeddings
-- and isn't starting now.

CREATE EXTENSION IF NOT EXISTS vector;

-- Lane 1: Memory -- persistent, whole-repo (unlike the MVP's per-PR
-- scoped FAISS index, this is meant to be kept fresh across runs).
CREATE TABLE IF NOT EXISTS code_chunks (
    id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    repo         TEXT         NOT NULL,
    path         TEXT         NOT NULL,
    symbol       TEXT,
    chunk_index  INT          NOT NULL,
    start_line   INT          NOT NULL,
    content      TEXT         NOT NULL,
    embedding    VECTOR(384)  NOT NULL,
    token_count  INT,
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (repo, path, chunk_index)
);

CREATE INDEX IF NOT EXISTS code_chunks_emb_idx
    ON code_chunks USING hnsw (embedding vector_cosine_ops);
-- hnsw, not ivfflat: no training step needed, better recall at this scale.
-- pgvectorscale's DiskANN isn't available (Tiger's own extension); hnsw is
-- pgvector core and keeps its whole graph in RAM -- fine at thousands of
-- chunks, a real limitation at the millions-of-chunks scale the original
-- doc's DiskANN section was written for. Not a concern at this project's
-- actual size; flagged so it isn't quietly forgotten if that changes.

ALTER TABLE code_chunks
    ADD COLUMN IF NOT EXISTS content_tsv TSVECTOR
        GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;

CREATE INDEX IF NOT EXISTS code_chunks_fts_idx
    ON code_chunks USING GIN (content_tsv);

-- Freshness tracking so ingestion only re-embeds changed files.
CREATE TABLE IF NOT EXISTS repo_file_index (
    repo            TEXT         NOT NULL,
    path            TEXT         NOT NULL,
    content_hash    TEXT         NOT NULL,
    last_indexed_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (repo, path)
);

-- Lane 2: Time -- agent events. A plain indexed table, NOT a real
-- hypertable (see note at top of file). Correct, not auto-partitioned.
CREATE TABLE IF NOT EXISTS agent_events (
    id            UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    ts            TIMESTAMPTZ  NOT NULL DEFAULT now(),
    review_id     UUID         NOT NULL,
    agent         TEXT         NOT NULL,
    span_id       UUID         NOT NULL DEFAULT gen_random_uuid(),
    parent_span   UUID,
    event_type    TEXT         NOT NULL,
    model         TEXT,
    tokens_in     INT,
    tokens_out    INT,
    cost_usd      NUMERIC(10,6),
    latency_ms    INT,
    outcome       TEXT,
    confidence    NUMERIC(4,3),
    payload       JSONB
);

CREATE INDEX IF NOT EXISTS agent_events_ts_idx ON agent_events (ts DESC);
CREATE INDEX IF NOT EXISTS agent_events_review_idx ON agent_events (review_id, ts);

-- Lane 3: Truth -- ordinary relational data.
CREATE TABLE IF NOT EXISTS pr_review_records (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    repo                TEXT         NOT NULL,
    pr_number           INT          NOT NULL,
    base_sha            TEXT         NOT NULL,
    head_sha            TEXT         NOT NULL,
    overall_confidence  NUMERIC(4,3) NOT NULL,
    has_critical        BOOLEAN      NOT NULL,
    action              TEXT         NOT NULL,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (repo, pr_number, head_sha)
);

CREATE TABLE IF NOT EXISTS finding_records (
    id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id    UUID         NOT NULL REFERENCES pr_review_records(id) ON DELETE CASCADE,
    agent_type   TEXT         NOT NULL,
    severity     TEXT         NOT NULL,
    category     TEXT         NOT NULL,
    summary      TEXT         NOT NULL,
    file_path    TEXT         NOT NULL,
    line_start   INT          NOT NULL,
    line_end     INT          NOT NULL,
    rationale    TEXT         NOT NULL,
    suggestion   TEXT,
    confidence   NUMERIC(4,3) NOT NULL
);

CREATE INDEX IF NOT EXISTS finding_records_review_idx ON finding_records (review_id);

CREATE TABLE IF NOT EXISTS hitl_reviews (
    id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id    UUID         NOT NULL REFERENCES pr_review_records(id) ON DELETE CASCADE,
    status       TEXT         NOT NULL DEFAULT 'pending',  -- pending|approved|rejected
    assigned_to  TEXT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    resolved_at  TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS hitl_feedback (
    id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    finding_id   UUID         NOT NULL REFERENCES finding_records(id) ON DELETE CASCADE,
    review_id    UUID         NOT NULL REFERENCES pr_review_records(id) ON DELETE CASCADE,
    disputed_by  TEXT         NOT NULL,
    comment      TEXT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);
