import argparse
import hashlib
import hmac
import json
import os
import urllib.request


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--order-id", required=True)
    parser.add_argument("--idempotency-key", required=True)
    parser.add_argument("--bad-sig", action="store_true")
    args = parser.parse_args()

    secret = os.environ.get("WEBHOOK_SECRET")
    if not secret:
        parser.error("WEBHOOK_SECRET must be set")

    payload = {
        "external_ticket_id": f"TCK-{args.idempotency_key}",
        "customer_email": "user@example.com",
        "subject": "Order sync issue",
        "body": "Customer reports SSO login failure and delayed order update.",
        "crm_order_id": args.order_id,
    }
    body = json.dumps(payload).encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    signature = "sha256=invalid" if args.bad_sig else f"sha256={digest}"

    request = urllib.request.Request(
        "http://localhost:8000/webhooks/ticket",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Idempotency-Key": args.idempotency_key,
            "X-ResolveFlow-Signature": signature,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status_code = response.status
            response_body = response.read()
    except urllib.request.HTTPError as error:
        status_code = error.code
        response_body = error.read()

    print(f"HTTP {status_code}")
    print(json.dumps(json.loads(response_body.decode("utf-8"))))


if __name__ == "__main__":
    main()
