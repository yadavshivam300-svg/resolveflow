import csv
import io

import structlog
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from psycopg.errors import UniqueViolation
from pydantic import ValidationError

from app.db import get_db_pool
from app.schemas import (
    CustomerCSVRow,
    CustomerIngestReport,
    RowError,
    TierSLASummary,
)

logger = structlog.get_logger(__name__)
router = APIRouter(tags=["customers"])

REQUIRED_COLUMNS = {"external_id", "email", "company_name", "tier", "sla_hours"}

UPSERT_CUSTOMER_SQL = """
INSERT INTO customers (external_id, email, company_name, tier, sla_hours)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (external_id) DO UPDATE
SET email        = EXCLUDED.email,
    company_name = EXCLUDED.company_name,
    tier         = EXCLUDED.tier,
    sla_hours    = EXCLUDED.sla_hours,
    updated_at   = NOW()
RETURNING (xmax = 0) AS was_inserted;
"""

SLA_SUMMARY_SQL = """
WITH tier_stats AS (
    SELECT
        c.tier,
        COUNT(DISTINCT c.id)                        AS customer_count,
        ROUND(AVG(c.sla_hours)::numeric, 2)         AS avg_sla_hours,
        MIN(c.sla_hours)                            AS min_sla_hours,
        MAX(c.sla_hours)                            AS max_sla_hours,
        COUNT(t.id)                                 AS ticket_count
    FROM customers c
    LEFT JOIN tickets t ON t.customer_id = c.id
    GROUP BY c.tier
)
SELECT
    tier,
    customer_count,
    ROUND(
        100.0 * customer_count / NULLIF(SUM(customer_count) OVER (), 0),
        2
    ) AS share_of_customers_pct,
    avg_sla_hours,
    min_sla_hours,
    max_sla_hours,
    ticket_count,
    DENSE_RANK() OVER (ORDER BY avg_sla_hours ASC) AS sla_strictness_rank
FROM tier_stats
ORDER BY sla_strictness_rank ASC;
"""


@router.post("/ingest/customers", response_model=CustomerIngestReport)
async def ingest_customers(file: UploadFile = File(...)) -> CustomerIngestReport:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expected a .csv file upload",
        )

    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")  # handles Excel UTF-8 BOM cleanly
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must be UTF-8 encoded",
        ) from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(set(reader.fieldnames)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"CSV missing required columns: {sorted(REQUIRED_COLUMNS)}",
        )

    total_rows = 0
    errors: list[RowError] = []
    # Deduplicate within the uploaded file using last-write-wins on external_id
    deduped: dict[str, tuple[int, CustomerCSVRow]] = {}
    deduplicated_in_batch = 0

    for row_number, raw_row in enumerate(reader, start=2):
        total_rows += 1
        try:
            validated = CustomerCSVRow.model_validate(raw_row)
        except ValidationError as exc:
            first_msg = exc.errors()[0]["msg"]
            errors.append(
                RowError(
                    row_number=row_number,
                    external_id=(raw_row.get("external_id") or "").strip() or None,
                    reason=first_msg,
                )
            )
            continue

        if validated.external_id in deduped:
            deduplicated_in_batch += 1
        deduped[validated.external_id] = (row_number, validated)

    inserted = 0
    updated = 0
    pool = get_db_pool()

    async with pool.connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                for row_number, customer in deduped.values():
                    try:
                        # Nested transaction creates a Postgres SAVEPOINT so an
                        # email UniqueViolation skips only this row, not the batch.
                        async with conn.transaction():
                            await cur.execute(
                                UPSERT_CUSTOMER_SQL,
                                (
                                    customer.external_id,
                                    customer.email,
                                    customer.company_name,
                                    customer.tier,
                                    customer.sla_hours,
                                ),
                            )
                            result = await cur.fetchone()
                            if result and result[0]:
                                inserted += 1
                            else:
                                updated += 1
                    except UniqueViolation:
                        errors.append(
                            RowError(
                                row_number=row_number,
                                external_id=customer.external_id,
                                reason=f"email {customer.email!r} already belongs to another external_id",
                            )
                        )

    logger.info(
        "customers_ingested",
        total_rows=total_rows,
        inserted=inserted,
        updated=updated,
        deduplicated_in_batch=deduplicated_in_batch,
        failed=len(errors),
    )

    return CustomerIngestReport(
        total_rows=total_rows,
        inserted=inserted,
        updated=updated,
        deduplicated_in_batch=deduplicated_in_batch,
        failed=len(errors),
        errors=errors,
    )


@router.get("/customers/sla-summary", response_model=list[TierSLASummary])
async def get_sla_summary() -> list[TierSLASummary]:
    pool = get_db_pool()
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(SLA_SUMMARY_SQL)
            rows = await cur.fetchall()

    return [
        TierSLASummary(
            tier=row[0],
            customer_count=row[1],
            share_of_customers_pct=float(row[2]),
            avg_sla_hours=float(row[3]),
            min_sla_hours=row[4],
            max_sla_hours=row[5],
            ticket_count=row[6],
            sla_strictness_rank=row[7],
        )
        for row in rows
    ]