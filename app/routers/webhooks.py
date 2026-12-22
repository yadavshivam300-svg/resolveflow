import structlog
from fastapi import APIRouter, Header, HTTPException, Request, status
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from app.config import get_settings
from app.db import get_db_pool
from app.schemas import TicketWebhookPayload, TicketWebhookResponse
from app.security import verify_hmac_signature
from app.services.crm_client import CRMClient

logger = structlog.get_logger(__name__)
router = APIRouter(tags=["webhooks"])

_crm_client: CRMClient | None = None


def get_crm_client() -> CRMClient:
    global _crm_client
    if _crm_client is None:
        settings = get_settings()
        _crm_client = CRMClient(base_url=settings.crm_base_url)
    return _crm_client


def _deterministic_triage(subject: str, body: str, tier: str | None) -> tuple[str, str, str]:
    """Phase 3 deterministic fallback before Phase 4 adds Hybrid RAG + LLM."""
    text = f"{subject} {body}".lower()
    if any(k in text for k in ("outage", "down", "sso", "500")):
        severity = "P1" if tier == "enterprise" else "P2"
        return severity, "platform-sre", "Escalated to Platform SRE for immediate incident review."
    if any(k in text for k in ("refund", "invoice", "billing", "charged")):
        return "P3", "billing-ops", "Routed to Billing Ops to verify invoice and refund eligibility."
    return "P3", "support-general", "Logged for standard support queue follow-up."


@router.post("/webhooks/ticket", response_model=TicketWebhookResponse)
async def receive_ticket_webhook(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    signature: str | None = Header(default=None, alias="X-ResolveFlow-Signature"),
) -> TicketWebhookResponse:
    settings = get_settings()
    raw_body = await request.body()

    if not verify_hmac_signature(settings.webhook_secret, raw_body, signature):
        logger.warning("webhook_invalid_signature")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing HMAC-SHA256 signature",
        )

    if not idempotency_key or not idempotency_key.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Idempotency-Key header",
        )
    key = idempotency_key.strip()

    try:
        payload = TicketWebhookPayload.model_validate_json(raw_body)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc

    pool = get_db_pool()

    # 1. Fast-path idempotency check: avoid re-calling CRM on retries
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT t.id, t.external_ticket_id, c.tier, t.crm_enrichment,
                       t.severity, t.route_team, t.triage_mode
                FROM tickets t
                LEFT JOIN customers c ON c.id = t.customer_id
                WHERE t.idempotency_key = %s
                """,
                (key,),
            )
            existing = await cur.fetchone()
            if existing:
                return TicketWebhookResponse(
                    ticket_id=existing[0],
                    idempotency_key=key,
                    external_ticket_id=existing[1],
                    deduplicated=True,
                    customer_tier=existing[2],
                    crm_enrichment=existing[3],
                    severity=existing[4],
                    route_team=existing[5],
                    triage_mode=existing[6],
                )

            # 2. Look up customer tier for SLA-aware triage
            await cur.execute(
                "SELECT id, tier FROM customers WHERE email = %s",
                (payload.customer_email.lower(),),
            )
            cust_row = await cur.fetchone()
            customer_id = cust_row[0] if cust_row else None
            customer_tier = cust_row[1] if cust_row else None

    # 3. Enrich with legacy CRM (never hold a DB connection open across external HTTP!)
    crm_enrichment: dict[str, object] = {}
    if payload.crm_order_id:
        crm_enrichment = await get_crm_client().fetch_order(payload.crm_order_id)

    severity, route_team, draft_response = _deterministic_triage(
        payload.subject, payload.body, customer_tier
    )

    # 4. Race-safe insert using ON CONFLICT (idempotency_key) DO NOTHING
    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO tickets (
                        idempotency_key, external_ticket_id, customer_id,
                        subject, body, crm_order_id, crm_enrichment,
                        severity, route_team, draft_response,
                        cited_runbook_id, confidence, triage_mode
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, %s, 'fallback')
                    ON CONFLICT (idempotency_key) DO NOTHING
                    RETURNING id
                    """,
                    (
                        key,
                        payload.external_ticket_id,
                        customer_id,
                        payload.subject,
                        payload.body,
                        payload.crm_order_id,
                        Jsonb(crm_enrichment),
                        severity,
                        route_team,
                        draft_response,
                        0.6,
                    ),
                )
                inserted_row = await cur.fetchone()
                if inserted_row:
                    ticket_id = inserted_row[0]
                    deduplicated = False
                else:
                    # Concurrent duplicate beat us to the insert
                    await cur.execute(
                        "SELECT id FROM tickets WHERE idempotency_key = %s",
                        (key,),
                    )
                    ticket_id = (await cur.fetchone())[0]
                    deduplicated = True

    return TicketWebhookResponse(
        ticket_id=ticket_id,
        idempotency_key=key,
        external_ticket_id=payload.external_ticket_id,
        deduplicated=deduplicated,
        customer_tier=customer_tier,
        crm_enrichment=crm_enrichment,
        severity=severity,
        route_team=route_team,
        triage_mode="fallback",
    )