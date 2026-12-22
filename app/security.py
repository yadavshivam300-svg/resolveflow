import hashlib
import hmac


def compute_hmac_signature(secret: str, raw_body: bytes) -> str:
    digest = hmac.new(
        key=secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    return f"sha256={digest}"


def verify_hmac_signature(secret: str, raw_body: bytes, header_value: str | None) -> bool:
    if not header_value or not header_value.startswith("sha256="):
        return False
    expected = compute_hmac_signature(secret, raw_body)
    return hmac.compare_digest(expected, header_value)