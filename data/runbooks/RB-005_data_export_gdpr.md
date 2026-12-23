# GDPR and SOC2 Data Export Runbook

## Symptoms

A customer or authorized representative requests export of personal data, an account data package, or deletion of an account. Requests may cite GDPR, SOC2 evidence needs, data residency, or internal retention policies. Confirm the request's scope, requester identity, tenant, and whether it concerns export, deletion, or both.

## Diagnosis Steps

1. Record the requester, account, data categories, export format, affected regions, and preferred delivery method.
2. Verify identity and authorized account ownership through the approved trust and security workflow.
3. Check the deletion versus export scope: active tenants, audit records, backups, integrations, and contracted retention obligations.
4. Start the internal 72-hour SLA clock only after verification succeeds, and record the deadline and audit trail.

## Resolution / Escalation Policy

Prepare the approved export in the documented format, verify completeness and redaction, and deliver it through the secure transfer channel. Deletion requests require confirmation of dependencies and legal or contractual retention exceptions before irreversible removal. Never delete data from backups outside the documented lifecycle. Escalate legal interpretation, identity uncertainty, or cross-region exceptions to `trust-security`; do not promise completion before the required review.

## Routing & Severity

Route to `trust-security` and assign P3. Begin the 72-hour verification and resolution SLA immediately after a valid request is authenticated. Notify the requester of identity or scope issues without exposing other tenant data, and retain evidence of approval and completion.
