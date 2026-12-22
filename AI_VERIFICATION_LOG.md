# AI Code Verification & Audit Log

Tracks concrete defects, deprecated patterns, and reliability risks caught while auditing AI-assisted code during ResolveFlow development.

| Date | Area | Issue / Risk Audited | Resolution |
| :--- | :--- | :--- | :--- |
| 2026-12-16 | Infra & DB | Verified Postgres `GENERATED ALWAYS` `tsvector` requires explicit `'english'` regconfig (immutable) and `AsyncConnectionPool` uses `open=False` + `await open()` inside FastAPI `lifespan`. | Enforced in `001_initial_schema.sql`, `app/db.py`, and `.github/copilot-instructions.md`. |
| 2026-12-17 | Phase 2 — Pydantic Unit Tests | Copilot's `test_customer_validation.py` skipped `TIER_ALIASES` mappings (`ent`, `professional`, `starter`), passed `sla_hours` as `int` instead of CSV `str`, omitted `le=720` and whitespace-only field boundaries, and asserted brittle display text (`msg`). | Added parametrized tests for alias normalization, CSV string-to-int coercion (`int_parsing`), `less_than_equal` / `string_too_short` boundaries, and stable `type`/`loc`/`ctx` assertions. |
| 2026-12-22 | Phase 3 — Webhook Test Script | Copilot generated `send_test_webhook.py` with `{"order_id": ...}`, omitting 4 required `TicketWebhookPayload` fields and using the wrong key (`order_id` instead of `crm_order_id`), causing HTTP 422. | Updated payload dict to match `app/schemas.py` (`external_ticket_id`, `customer_email`, `subject`, `body`, `crm_order_id`) and re-verified against live webhook endpoint. |