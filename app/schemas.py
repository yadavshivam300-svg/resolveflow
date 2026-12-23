import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TIER_ALIASES: dict[str, str] = {
    "ent": "enterprise",
    "enterprise": "enterprise",
    "pro": "pro",
    "professional": "pro",
    "free": "free",
    "starter": "free",
}


class CustomerCSVRow(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    external_id: str = Field(min_length=1, max_length=128)
    email: str
    company_name: str = Field(min_length=1, max_length=255)
    tier: Literal["free", "pro", "enterprise"]
    sla_hours: int = Field(gt=0, le=720)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("email must be a string")
        cleaned = value.strip().lower()
        if not EMAIL_RE.match(cleaned):
            raise ValueError(f"invalid email format: {cleaned!r}")
        return cleaned

    @field_validator("tier", mode="before")
    @classmethod
    def normalize_tier(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("tier must be a string")
        key = value.strip().lower()
        if key not in TIER_ALIASES:
            raise ValueError(f"unsupported tier: {value!r}")
        return TIER_ALIASES[key]


class RowError(BaseModel):
    row_number: int
    external_id: str | None = None
    reason: str


class CustomerIngestReport(BaseModel):
    total_rows: int
    inserted: int
    updated: int
    deduplicated_in_batch: int
    failed: int
    errors: list[RowError]


class TierSLASummary(BaseModel):
    tier: str
    customer_count: int
    share_of_customers_pct: float
    avg_sla_hours: float
    min_sla_hours: int
    max_sla_hours: int
    ticket_count: int
    sla_strictness_rank: int

class TicketWebhookPayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    external_ticket_id: str = Field(min_length=1, max_length=128)
    customer_email: str
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=10000)
    crm_order_id: str | None = Field(default=None, max_length=128)


class TicketWebhookResponse(BaseModel):
    ticket_id: int
    idempotency_key: str
    external_ticket_id: str
    deduplicated: bool
    customer_tier: str | None
    crm_enrichment: dict[str, object]
    severity: str
    route_team: str
    triage_mode: str
    cited_runbook_id: str | None = None
    confidence: float
    draft_response: str    