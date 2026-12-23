# SAML SSO Login Outage

## Symptoms

Enterprise users cannot complete SAML-based sign-in and receive `ERR_SAML_ASSERTION_EXPIRED` or repeated redirects to the identity provider. The issue may affect an entire customer domain or only a subset of users. Confirm whether the failure began with an IdP certificate rotation, metadata change, clock drift, or ResolveFlow configuration update.

## Diagnosis Steps

1. Record the tenant ID, identity provider, timestamp, and affected email domain.
2. Verify that IdP and ResolveFlow clocks are synchronized and that the assertion's `NotBefore` and `NotOnOrAfter` timestamps are valid.
3. Inspect recent SSO configuration and certificate changes. Compare the active certificate and entity IDs against the customer's IdP metadata.
4. Use a known-good test account to isolate a provider-wide outage from an account or attribute-mapping problem.

## Resolution / Escalation Policy

Roll back only the most recent trusted configuration change and synchronize certificates or metadata when the correct values are confirmed. If IdP-side diagnostics remain unclear, temporarily preserve current sessions and provide a provider-approved fallback only with customer authorization. Escalate persistent assertion validation failures to `platform-sre` and include sanitized logs and timestamps.

## Routing & Severity

Route to `platform-sre`. Assign P1 when any enterprise customer experiences a login outage; use P2 for non-enterprise tenants or when enterprise service remains partially available. Update the incident status every 30 minutes for P1 and document customer impact and recovery time.
