# Security and threat model

**Sandbox only; not certified, production-ready, or connected to live merchant/supplier accounts.** This demo is single-tenant and treats signed ingress as a trusted gateway assertion, not proof of customer identity.

| Threat | Implemented demo control | Production requirement |
|---|---|---|
| Forged lead/payment | HMAC-SHA256 over timestamp and raw body, five-minute window, separate secrets | Provider-native signature verification, authenticated fetch of provider payment state, source-specific credentials |
| Replay / duplicate | Unique source+event ID, payload digest, conflict on changed payload, unique payment reference and lead order | Provider idempotency keys, retry/reconciliation after ambiguous external responses |
| Prompt injection | Message is untrusted; classifier has no tools; fixed response templates; backend alone authorizes quote and checkout | Red-team tests, output schema validation, DLP; regex is only a heuristic and not a security boundary |
| Unauthorized data access | Operator key gates customer and transaction APIs; body/schema limits | SSO, RBAC, tenant/row isolation, verified channel identity, TLS, WAF/rate limits, secret vault |
| Incorrect payment | Exact amount and currency, accepted order required, separate state, expired quotes enter review | Signed provider webhook plus authoritative API lookup; fraud checks and settlement reconciliation |
| Paid but booking failed | Persist paid and failed separately; recovery state, notification; never pretend booking succeeded | Check PNR/ticket status before retry, supplier idempotency, authorized refund/void, finance approval |
| CRM failure | Transactional outbox, bounded retries and dead-letter state | Durable queue monitoring, alerting, CRM status mapping, idempotent writes, manual replay |
| Sensitive data | No card fields; no raw enquiry persisted; no secrets checked in; no real outbound messages by default | Encrypt PII and backups, retention/deletion, consent provenance, redact logs, PCI-hosted checkout, legal review |

The generic webhook format is NOT the native Google, Meta, Stripe or airline format. A provider-specific trusted gateway must verify and normalize it; never expose signing keys to a browser. An email alone is not identity verification. Never merge customer records on an unverified email or reveal private history on a new channel. The sample signed gateway must supply verified identifiers. The demo operator key grants broad access; do not expose the service publicly. Rotate secrets independently. Never pass customer card numbers, CVV or OTPs to the AI.

LLM classification is opt-in through environment variables and requires an approved data-processing arrangement and pre-redaction upstream. No AI output can set prices, verify payments, issue tickets or authorize refunds. The deterministic classifier is an offline fallback, not a trained predictive model. The score is a rule-based priority, not a probability.

Known limits: SQLite is for tests/local single-process demonstrations, not concurrency verification. The demo worker simulates booking, replies and follow-ups; no payment checkout or refund is performed. Failed payment is stored separately and audited; a trusted operator may reauthorize a pending attempt before quote expiry. No refund execution or cancellation endpoint is exposed. Recovery is manual by design. The contact adapter alone is live-capable but untested against vendor accounts. No raw secrets or real customer data should be used in the demo. Production requires migrations, secure network and database configuration, independent penetration testing, backup recovery drills, concurrency/load tests and reviewed provider contracts.
