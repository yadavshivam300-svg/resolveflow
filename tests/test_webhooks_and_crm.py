import time

from app.security import compute_hmac_signature, verify_hmac_signature
from app.services.crm_client import SimpleCircuitBreaker


def test_verify_hmac_signature() -> None:
    secret = "test-secret"
    raw_body = b'{"event":"created"}'
    signature = compute_hmac_signature(secret, raw_body)

    assert verify_hmac_signature(secret, raw_body, signature)
    assert not verify_hmac_signature(secret, raw_body + b" ", signature)

    for header_value in (None, "", "deadbeef"):
        assert not verify_hmac_signature(secret, raw_body, header_value)


def test_simple_circuit_breaker_failure_recovery_and_reset() -> None:
    breaker = SimpleCircuitBreaker(failure_threshold=3, recovery_seconds=0.05)

    assert breaker.state == "closed"
    assert breaker.allow_request()

    breaker.record_failure()
    assert breaker.state == "closed"
    assert breaker.allow_request()

    breaker.record_failure()
    assert breaker.state == "closed"
    assert breaker.allow_request()

    breaker.record_failure()
    assert breaker.state == "open"
    assert not breaker.allow_request()

    time.sleep(0.06)
    assert breaker.state == "half_open"
    assert breaker.allow_request()

    breaker.record_success()
    assert breaker.state == "closed"
    assert breaker._failures == 0
