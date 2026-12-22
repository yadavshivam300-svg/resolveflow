import time
from typing import Any

import httpx
import structlog
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

logger = structlog.get_logger(__name__)


class RetryableCRMError(Exception):
    """Transient upstream failure (429 / 5xx) eligible for backoff retry."""


class CircuitBreakerOpenError(Exception):
    """Raised when the CRM circuit breaker is open to fail fast."""


class SimpleCircuitBreaker:
    def __init__(self, failure_threshold: int = 3, recovery_seconds: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        if self._opened_at is None:
            return "closed"
        if (time.monotonic() - self._opened_at) >= self.recovery_seconds:
            return "half_open"
        return "open"

    def allow_request(self) -> bool:
        return self.state != "open"

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._opened_at = time.monotonic()

    def reset(self) -> None:
        self._failures = 0
        self._opened_at = None


class CRMClient:
    def __init__(self, base_url: str, timeout_seconds: float = 1.5) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = httpx.Timeout(
            connect=1.0,
            read=timeout_seconds,
            write=1.0,
            pool=1.0,
        )
        self.breaker = SimpleCircuitBreaker(failure_threshold=3, recovery_seconds=30.0)

    async def fetch_order(self, order_id: str) -> dict[str, Any]:
        if not self.breaker.allow_request():
            logger.warning("crm_circuit_open", order_id=order_id)
            return {
                "status": "degraded",
                "reason": "circuit_breaker_open",
                "order_id": order_id,
            }

        url = f"{self.base_url}/mock-crm/orders/{order_id}"
        attempts = 0

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async for attempt in AsyncRetrying(
                    stop=stop_after_attempt(3),
                    wait=wait_random_exponential(multiplier=0.2, max=2.0),
                    retry=retry_if_exception_type(
                        (RetryableCRMError, httpx.TimeoutException, httpx.ConnectError)
                    ),
                    reraise=True,
                ):
                    with attempt:
                        attempts += 1
                        resp = await client.get(url)
                        if resp.status_code == 429 or resp.status_code >= 500:
                            logger.warning(
                                "crm_transient_failure",
                                order_id=order_id,
                                status_code=resp.status_code,
                                attempt=attempts,
                            )
                            raise RetryableCRMError(f"CRM returned HTTP {resp.status_code}")
                        if resp.status_code == 404:
                            # Permanent client error: do NOT retry, do NOT trip breaker
                            return {
                                "status": "not_found",
                                "order_id": order_id,
                                "attempts": attempts,
                            }
                        resp.raise_for_status()
                        payload = resp.json()
                        self.breaker.record_success()
                        return {
                            "status": "ok",
                            "attempts": attempts,
                            "data": payload,
                        }
        except (RetryableCRMError, httpx.TimeoutException, httpx.ConnectError) as exc:
            self.breaker.record_failure()
            logger.error(
                "crm_enrichment_failed",
                order_id=order_id,
                attempts=attempts,
                breaker_state=self.breaker.state,
                error=str(exc),
            )
            return {
                "status": "degraded",
                "reason": type(exc).__name__,
                "attempts": attempts,
                "order_id": order_id,
            }