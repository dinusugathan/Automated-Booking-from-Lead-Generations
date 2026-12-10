# Automated Booking from Lead Generations

**AI-powered lead-to-revenue automation | Python + FastAPI + PostgreSQL | Zoho-first, HubSpot-compatible | No n8n**

A runnable, sandbox portfolio project for SME travel businesses. It demonstrates the journey from advertising enquiry through customer qualification, priority routing, quotation, authorized payment event, simulated booking, recovery and campaign-level reporting. It is not a deployed travel or payment system.

## Sandbox walkthrough

[Watch the 28-second Loom replay](https://www.loom.com/share/23b2cf4dd77f4104a955af510ed83d20)

The replay follows two signed synthetic enquiries through automatic quotes and simulated payment. The Google enquiry ends in a confirmed sandbox booking worth AED 2,500. The Meta enquiry moves to recovery with AED 850 paid and unconfirmed after a simulated supplier failure. Replaying either payment event returned a duplicate response.

The views below show the project’s **custom FastAPI dashboard** and were rendered from the dashboard and sales queue responses captured during the run. Zoho CRM and HubSpot are optional contact-sync integrations. This walkthrough uses the mock CRM adapter.

![Sandbox run after the two automatic quotes](docs/media/quoted-leads.png)

![Final sandbox metrics and the booking recovery queue](docs/media/booking-and-recovery.png)

## Quick start

Requirements: Python 3.11+ or Docker Compose. Generate independent secrets; never commit .env.

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
# Repeat three times; paste values into OPERATOR_KEY, LEAD_SECRET, PAYMENT_SECRET in .env
docker compose up --build
```

Open http://127.0.0.1:8000/docs for Swagger and http://127.0.0.1:8000/ui for the browser dashboard (enter the operator key). In another terminal (with Python dependencies installed):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
set -a; source .env; set +a
python -m scripts.demo
```

The script sends two synthetic enquiries, accepts quotes, signs sandbox payment events, replays payment events and demonstrates a confirmed booking and paid-but-failed booking. No real money, tickets or outbound customer messages are involved. For SQLite local use set DATABASE_URL=sqlite:///demo.db, then run uvicorn app.main:app and python -m app.worker in separate terminals (same environment; SQLite not intended for concurrent production jobs). Run python -m pytest -q for regression tests; tests use test.db.

## Features
| Capability | Demo implementation |
|---|---|
| Google/Meta leads | Signed normalized event, not live platform integration |
| Auto-replies and history | Intent classification, templates, local returning-customer lookup |
| Sales management | Rule-based scoring, sales/support queues, priority list |
| Follow-ups | Consent-based schedule, opt-out, simulated notifications |
| Quotes | Automatic sandbox quotation for high-priority ready leads, synthetic AED fare catalogue and expiry |
| Payments | Signed simulation events, exact amount/currency, replay detection |
| Booking | Deterministic sandbox supplier and failure recovery queue |
| CRM | Mock default; optional Zoho/HubSpot contact upsert adapter |
| Analytics | Protected JSON dashboard and browser interface by campaign, conversion, booked value, paid exposure |
| Security | Restricted operator endpoints, HMAC, validation, outbox, audit events |

## API
- POST /events/lead: signed normalized lead envelope (see scripts/demo.py)
- GET /leads: priority queue (operator key)
- POST /leads/{lead_id}/quote: quote (operator key)
- POST /orders/accept: independently verified acceptance (operator key)
- POST /events/payment: signed simulated payment
- GET /orders/{order_id}: verified internal state (operator key)
- POST /customers/{customer_id}/opt-out: stop follow-ups (operator key)
- GET /dashboard: campaign analytics (operator key)

All operator calls use X-Operator-Key. Signed events use X-Timestamp and X-Signature. Never distribute these credentials to customers. The CRM_TOKEN is optional and should only be configured for a vendor sandbox; default mock mode does not call external CRM. Use synthetic customer data. Optional LLM classification requires OPENAI_API_KEY and OPENAI_MODEL plus upstream redaction/approval; otherwise deterministic classification works offline.

## Documentation
- [Architecture, advantages and integration checklist](docs/ARCHITECTURE.md)
- [Security and failure handling](docs/SECURITY.md)
- [Zoho vs HubSpot budget comparison](docs/BUDGET.md)

## Design decisions
Use native CRM capabilities for standard customer management; custom Python for controlled business logic. Store critical internal transaction state in SQL, never in the LLM. The demo intentionally uses a PostgreSQL-backed outbox worker instead of adding Redis/Celery to the initial deployment; production may use a durable workflow service when needed. No real booking or payment provider is connected. CRM contact sync is optional and unverified against live accounts; deal sync and real communication require provider-specific deployment work.
