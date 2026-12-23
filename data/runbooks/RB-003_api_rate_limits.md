# API Rate Limit and 429 Runbook

## Symptoms

The API returns `429 Too Many Requests`, usually during traffic bursts or sustained quota consumption. Customers may report rejected jobs, retries without delay, or timeouts clustered around a usage threshold. Confirm whether the response includes a `Retry-After` header and which quota dimensions—per minute, per endpoint, or per tenant—are exhausted.

## Diagnosis Steps

1. Record request IDs, endpoint, tenant ID, timestamps, response headers, and the observed status-code count.
2. Review rate-limit counters and distinguish burst limits from daily or monthly quota exhaustion.
3. Check the customer's current plan, negotiated limits, recent growth, scheduled jobs, and retry behavior.
4. Verify that the response advertises the `Retry-After` delay and that a request is not being counted repeatedly after a retry.

## Resolution / Escalation Policy

Advise clients to honor `Retry-After`, then apply exponential backoff with jitter for later attempts. For example, wait the header's duration before retrying, then 1, 2, 4, and 8 seconds as appropriate, while stopping after a capped attempt policy. Smooth bursts with queues and avoid immediate parallel retries. Escalate limit misconfiguration or unexpected quota resets to `api-platform`; temporary burst quota increases require an approved plan or account exception.

## Routing & Severity

Route to `api-platform`. Assign P2 for enterprise customers or production incidents affecting business-critical workflows; otherwise assign P3. Document the quota type, retry behavior, and whether the current plan or a configuration change resolves the issue.
