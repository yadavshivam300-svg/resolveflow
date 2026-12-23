# Webhook Delivery and Signature Failure Runbook

## Symptoms

The receiving application rejects ResolveFlow webhooks or reports delivery retries. A failed validation often contains a HMAC mismatch, while transport failures may show connection resets or HTTP timeout responses. Confirm the exact payload, timestamp, endpoint version, and delivery ID rather than relying on a redelivered event copy.

## Diagnosis Steps

1. Retrieve the delivery attempt, target URL, response status or timeout, and `X-ResolveFlow-Signature` header.
2. Recompute HMAC-SHA256 using the exact raw request body and the endpoint's ResolveFlow signing secret. Do not hash a reserialized JSON object.
3. Verify constant-time signature comparison and confirm whether the endpoint implements timestamp/replay protection.
4. Check DNS, TLS, firewall rules, response latency, and server availability for timeout or network failures.

## Resolution / Escalation Policy

If the signature calculation is wrong, update the receiver to use the raw bytes and support the deployed signing scheme. Rotate a compromised secret only through the approved endpoint configuration process. For timeouts, the receiver should return quickly and perform expensive processing asynchronously. ResolveFlow retry policy applies; do not duplicate event side effects—verify delivery IDs and enforce idempotency. Escalate unresolved delivery, signing, or receiver infrastructure defects to `integrations-eng`.

## Routing & Severity

Route to `integrations-eng` and assign P2. This is P2 for webhook outages or repeated delivery failures affecting a production integration, including signature mismatches that block event processing. Include delivery IDs, endpoint host, response excerpts, and sanitized payload metadata in the escalation.
