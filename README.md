# ResolveFlow — AI Incident & Runbook Integration Gateway

A production-oriented FastAPI integration gateway demonstrating Forward Deployed Engineering patterns: messy customer data ingestion, HMAC-verified webhooks with idempotency, resilient external API enrichment, hybrid RAG triage (`PostgreSQL tsvector + pgvector`) with deterministic fallback, and automated LLM evaluation harnesses.

## Architecture

```mermaid
flowchart LR
    CSV[Messy Customer CSV] -->|POST /ingest/customers| API[FastAPI Gateway]
    RB[Markdown Runbooks] -->|POST /ingest/runbooks| API
    WH[Signed Webhook] -->|POST /webhooks/ticket| API
    API -->|Idempotent Upsert + Hybrid Search| PG[(PostgreSQL 16 + pgvector)]
    API -->|Retry + Backoff + Timeout| CRM[Flaky Legacy CRM API]
    API -->|Structured JSON Triage| LLM[LLM Provider + Rule Fallback]
```

## Build Roadmap
- [x] **Phase 1:** Dockerized FastAPI + PostgreSQL 16 (`pgvector`), async connection pool, SQL schema migrations, `/health` readiness check
- [x] **Phase 2:** Messy CSV ETL (`Pydantic v2` + idempotent upserts) & SQL SLA analytics
- [x] **Phase 3:** HMAC-SHA256 webhook verification, idempotency deduplication, resilient CRM connector (`httpx` + `tenacity`)
- [x] **Phase 4:** Hybrid RAG (`tsvector` + `pgvector`), structured LLM triage & deterministic fallback
- [ ] **Phase 5:** 25-case LLM eval harness, `structlog` tracing, GitHub Actions CI & cloud deployment

## Quickstart (Local)

```bash
cp .env.example .env
docker compose up --build
```

Verify service health and `pgvector` readiness:

```bash
curl -i http://localhost:8000/health
```