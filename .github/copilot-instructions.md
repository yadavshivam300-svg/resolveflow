# ResolveFlow — Engineering & AI Coding Guardrails

## Stack & Version Constraints
- Python 3.12 with strict type annotations on all function signatures.
- FastAPI using `@asynccontextmanager` `lifespan` (never deprecated `@app.on_event`).
- Pydantic v2 only (`model_validate`, `model_dump`, `ConfigDict`). Never use v1 `.parse_obj()`, `.dict()`, or `class Config`.
- PostgreSQL 16 + `pgvector` using `psycopg` v3 (`AsyncConnectionPool`), parameterized queries (`%s`) only. Never interpolate user input into SQL strings.
- Async HTTP calls via `httpx.AsyncClient` with explicit connect/read timeouts; never leave `timeout=None`.

## Reliability & Security Rules
- Always use `hmac.compare_digest` for webhook signature verification, never `==`.
- Every database write triggered by webhooks or ETL uploads must be idempotent (`ON CONFLICT ... DO UPDATE` or `DO NOTHING`).
- Never silently swallow exceptions in `except Exception: pass`. Log structured context with `request_id` and surface explicit HTTP status codes.
- Keep LLM provider calls behind a clean interface so unit tests and CI run offline using a deterministic mock provider.

## Testing Rules
- Use `pytest` with real validation/behavior assertions. Never write coverage-padding tests that mock out the unit under test.