# AI Code Verification & Audit Log

Tracks concrete defects, deprecated patterns, and reliability risks caught while auditing AI-assisted code during ResolveFlow development.

| Date | Area | Issue / Risk Audited | Resolution |
| :--- | :--- | :--- | :--- |
| 2026-12-16 | Infra & DB | Verified Postgres `GENERATED ALWAYS` `tsvector` requires explicit `'english'` regconfig (immutable) and `AsyncConnectionPool` uses `open=False` + `await open()` inside FastAPI `lifespan`. | Enforced in `001_initial_schema.sql`, `app/db.py`, and `.github/copilot-instructions.md`. |