# Duplicate Charge and Refund Runbook

## Symptoms

The customer reports duplicate charges, an unexpected invoice amount, or a disputed card transaction. Common signals include two identical invoice IDs or payments, a refunded but re-opened charge, or a mismatch between the contracted plan and billed amount. Verify that the customer has not confused separate invoices, tax, proration, or usage adjustments.

## Diagnosis Steps

1. Capture the customer account, invoice or charge IDs, transaction date, amount, currency, and billing portal evidence.
2. Check the payment provider and ResolveFlow ledger for duplicates, partial captures, retries, reversals, and idempotency keys.
3. Compare the invoice to the active plan, effective dates, discounts, credits, and usage records.
4. Confirm whether the request qualifies for the 14-day refund window and whether a refund or invoice credit is the appropriate remedy.

## Resolution / Escalation Policy

For a verified duplicate, reverse the duplicate payment or issue the supported refund method after validating account ownership. For disputed but legitimate charges, provide an invoice correction or credit and explain remaining line items. Do not promise timing or waive tax; coordinate exceptions and processor-level disputes with `billing-ops`. Keep the customer's original invoice and payment evidence linked to the case.

## Routing & Severity

Route to `billing-ops` and assign P3. Escalate suspected payment fraud or widespread duplicate processing, but preserve P3 as the normal severity for an individual duplicate charge or invoice dispute. Track the 14-day eligibility, refund decision, and final transaction reference in the case.
