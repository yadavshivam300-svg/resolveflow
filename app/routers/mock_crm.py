import asyncio

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/mock-crm", tags=["mock-crm"])

_attempts_by_order: dict[str, int] = {}


@router.get("/orders/{order_id}")
async def get_order(order_id: str) -> JSONResponse:
    if order_id.startswith("ORD-404-"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    if order_id.startswith("ORD-SLOW-"):
        await asyncio.sleep(3.0)

    if order_id.startswith("ORD-FLAKY-"):
        attempts = _attempts_by_order.get(order_id, 0) + 1
        _attempts_by_order[order_id] = attempts

        if attempts == 1:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"detail": "Temporary CRM failure"},
            )
        if attempts == 2:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded"},
                headers={"Retry-After": "1"},
            )

    if order_id.startswith("ORD-DOWN-"):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "CRM unavailable"},
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "order_id": order_id,
            "status": "shipped",
            "amount_usd": 499.0,
            "plan": "enterprise",
        },
    )


@router.post("/reset")
async def reset_attempts() -> dict[str, str]:
    _attempts_by_order.clear()
    return {"status": "reset"}
