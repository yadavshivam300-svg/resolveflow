from contextlib import asynccontextmanager
from typing import Any
from app.routers.customers import router as customers_router

import structlog
from fastapi import FastAPI, status
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import close_db_pool, get_db_pool, init_db_pool

from app.routers.mock_crm import router as mock_crm_router
from app.routers.webhooks import router as webhooks_router
from app.routers.runbooks import router as runbooks_router

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    logger.info("starting_application", env=settings.app_env)
    await init_db_pool()
    try:
        yield
    finally:
        await close_db_pool()
        logger.info("stopped_application")


app = FastAPI(
    title="ResolveFlow",
    description="AI Incident & Runbook Integration Gateway",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(customers_router)
app.include_router(mock_crm_router)
app.include_router(webhooks_router)
app.include_router(runbooks_router)

@app.get("/health", tags=["ops"])
async def health_check() -> JSONResponse:
    """Readiness check verifying Postgres connectivity and pgvector availability."""
    try:
        pool = get_db_pool()
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT 1,
                           EXISTS (
                               SELECT 1 FROM pg_extension WHERE extname = 'vector'
                           )
                    """
                )
                row = await cur.fetchone()
        pgvector_ready = bool(row and row[1])
        if not pgvector_ready:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "degraded", "database": "up", "pgvector": False},
            )
        payload: dict[str, Any] = {
            "status": "ok",
            "database": "up",
            "pgvector": True,
        }
        return JSONResponse(status_code=status.HTTP_200_OK, content=payload)
    except Exception as exc:
        logger.error("health_check_failed", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "database": "down", "pgvector": False},
        )