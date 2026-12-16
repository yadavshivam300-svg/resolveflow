-- Enable pgvector for semantic similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Customer accounts (ingested via messy CSVs with idempotent upserts)
CREATE TABLE IF NOT EXISTS customers (
    id              BIGSERIAL PRIMARY KEY,
    external_id     TEXT NOT NULL UNIQUE,
    email           TEXT NOT NULL UNIQUE,
    company_name    TEXT NOT NULL,
    tier            TEXT NOT NULL CHECK (tier IN ('free', 'pro', 'enterprise')),
    sla_hours       INTEGER NOT NULL CHECK (sla_hours > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Runbook chunks (hybrid full-text + vector search)
-- Using 768 dimensions: compatible with API embeddings (e.g., Gemini MRL 768d)
-- without bundling multi-GB PyTorch weights that OOM 512MB free cloud containers.
CREATE TABLE IF NOT EXISTS runbook_chunks (
    id              BIGSERIAL PRIMARY KEY,
    runbook_id      TEXT NOT NULL,
    title           TEXT NOT NULL,
    chunk_index     INTEGER NOT NULL,
    content         TEXT NOT NULL,
    tsv             TSVECTOR GENERATED ALWAYS AS (
                        to_tsvector('english', COALESCE(title, '') || ' ' || content)
                    ) STORED,
    embedding       vector(768),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (runbook_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_runbook_chunks_tsv
    ON runbook_chunks USING GIN (tsv);

CREATE INDEX IF NOT EXISTS idx_runbook_chunks_embedding
    ON runbook_chunks USING hnsw (embedding vector_cosine_ops);

-- 3. Ingested & triaged support tickets
CREATE TABLE IF NOT EXISTS tickets (
    id                  BIGSERIAL PRIMARY KEY,
    idempotency_key     TEXT NOT NULL UNIQUE,
    external_ticket_id  TEXT NOT NULL,
    customer_id         BIGINT REFERENCES customers(id) ON DELETE SET NULL,
    subject             TEXT NOT NULL,
    body                TEXT NOT NULL,
    crm_order_id        TEXT,
    crm_enrichment      JSONB NOT NULL DEFAULT '{}'::jsonb,
    severity            TEXT NOT NULL CHECK (severity IN ('P1', 'P2', 'P3', 'P4')),
    route_team          TEXT NOT NULL,
    draft_response      TEXT NOT NULL,
    cited_runbook_id    TEXT,
    confidence          DOUBLE PRECISION NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    triage_mode         TEXT NOT NULL CHECK (triage_mode IN ('llm', 'fallback')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tickets_customer_id ON tickets (customer_id);
CREATE INDEX IF NOT EXISTS idx_tickets_created_at ON tickets (created_at DESC);