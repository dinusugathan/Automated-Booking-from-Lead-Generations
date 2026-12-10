# Architecture, advantages and implementation guide

## Design
Reuse CRM workflows, assignment, Zia/Breeze, SalesIQ/customer agent, accounting and analytics where licensed. Do not recreate a CRM. Python handles secure transaction policy and external integration. No n8n, Zapier or other third-party workflow engine. Start with a modular monolith and PostgreSQL outbox; split services only when load or isolation justifies it.

```mermaid
flowchart TD
 A[Google and Meta ads] --> B[Trusted provider gateway]
 B --> C[FastAPI lead intake]
 C --> D[Read-only intent classifier and rules]
 D --> E[Priority sales or review queue]
 D --> F[Quote and verified acceptance]
 F --> G[Hosted checkout in production]
 G --> H[Verified payment event]
 H --> I[PostgreSQL transaction and outbox]
 I --> J[Booking worker]
 J --> K[Confirmed or recovery]
 I --> L[CRM adapter and notification outbox]
 L --> M[Zoho or HubSpot]
 K --> N[Campaign dashboard]
 M --> N
```

## Advantages
- Faster enquiry response and continuity for repeat customers; no need to repeat the same details.
- Prioritized lead queues rather than first-come-first-served; measure response SLA and conversion uplift.
- CRM independence: the same booking/payment logic can support customers on different CRMs.
- Transaction safety: separate payment and booking status, replay protection, durable job records.
- Reduced software duplication and potential licensing savings; use native CRM capabilities first.
- Revenue visibility: confirmed booking value and conversion by campaign, plus paid-but-unconfirmed exposure.
- Clear human handoff for suspicious, unsupported or failed cases.

## Actual demo vs production design
Working demo: normalized signed lead/payment endpoints, local customer reference/history, read-only optional LLM, deterministic score and reply, queue assignment, one consent-based scheduled follow-up, automatic synthetic quotes for high-priority ready leads, explicit operator acceptance, simulated supplier success/failure, outbox, contact adapter, JSON dashboard and browser UI.
Not implemented live: Google/Meta ingestion adapters, WhatsApp/email delivery, full CRM deal/pipeline/task synchronization, native Zia/Breeze setup, hosted payment checkout, independent provider reconciliation, actual GDS booking/ticketing, refunds, accounting, ad conversion feedback, advanced BI integration or machine learning training. Do not claim actual sales impact from synthetic data.

## Integration checklist
1. Configure Zoho CRM contacts/deals and custom external lead/order ID, source, campaign, priority, verified payment/booking status, and follow-up fields. Set permissions and assignment rules. Equivalent HubSpot properties can be mapped.
2. Connect Google/Meta webhooks with provider-specific authentication and lead retrieval. Preserve consent and click identifiers; verify identity separately. Normalize into signed event envelope.
3. Configure SalesIQ/Zia or Breeze for communication and knowledge; use API tools only for safe read actions. Customer acceptance must be independently verified.
4. Configure provider-hosted payment links, verify provider events and amounts with provider API, use idempotency keys. GDS/NDC fare quote and hold must be checked before collecting money. For uncertain booking status, reconcile before retry. Finance approval or policy-controlled refund/void.
5. Project verified status and outbox events to CRM deal/tasks and accounting. Do not let CRM status authorize another charge.
6. Connect Zoho Analytics or HubSpot reports to confirmed revenue, actual margin, costs and funnel. Send eligible consented offline conversions to Google Data Manager and Meta Conversions API after deduplication; avoid double counting and raw PII.
7. Measure outcomes with randomized holdouts and baseline SLA, conversion, cost per confirmed booking, contribution margin, failure recovery and customer satisfaction. Scores need calibration with real data.

## Ownership
CRM owns customer relationships and marketing preferences in production; PostgreSQL owns internal transaction state; payment and booking suppliers own their external outcomes. Local customer table is a demo mirror/reference, not a second production CRM. CRM synchronization is eventually consistent; use external IDs, field ownership and reconciliation. Operational dashboards must clearly distinguish confirmed booking value from profit.
