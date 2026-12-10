# Automated Booking from Lead Generations

**Customer enquiry automation and sales conversion for travel SMEs | Python + FastAPI + PostgreSQL**

The goal is to handle customer enquiries automatically and move each lead toward a sale. The workflow uses customer history and enquiry intent to prepare a reply, qualify the lead, and choose the next action. It can schedule a consent-based follow-up, prioritize the enquiry for a sales or support agent, or quote a fare when the customer is ready to buy.

For customers who accept a quote, the workflow verifies payment and tracks booking or recovery. A custom dashboard connects the original campaign to sales outcomes and gives agents a prioritized queue. This runnable sandbox uses synthetic enquiries, simulated replies and payments, and a simulated booking supplier.

## Sandbox walkthrough

[Watch the 28-second Loom replay](https://www.loom.com/share/23b2cf4dd77f4104a955af510ed83d20)

The replay shows the ready-to-buy path. Two signed synthetic enquiries qualify for automatic quotes and proceed to simulated payment. The Google enquiry ends in a confirmed sandbox booking worth AED 2,500. The Meta enquiry moves to recovery with AED 850 paid and unconfirmed after a simulated supplier failure. Replaying either payment event returned a duplicate response.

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

### Automated enquiry handling and sales follow-up

- **Google and Meta lead intake.** A single API accepts signed, normalized enquiry events tagged with the ad source and campaign. It checks the signature and timestamp, detects duplicate submissions, and tracks attribution through to booking. The demo sends synthetic events through this API.
- **Customer history and automated replies.** The workflow looks up the customer by email, recognizes returning customers, classifies enquiry intent, and prepares a templated reply. Classification runs offline by default, with an optional LLM adapter. The worker simulates message delivery.
- **Lead scoring and agent routing.** Rules use signals such as intent, urgency, budget confirmation, and returning-customer status to calculate a priority score. The resulting stage and assignment help sales and support teams decide which enquiries to handle first.
- **Consent-based follow-ups.** Eligible leads get a scheduled follow-up based on priority and consent. A customer opt-out clears scheduled follow-ups, and the worker checks consent before processing a queued follow-up.

### Closing the sale and handling exceptions

- **Automatic quotations.** Eligible high-priority leads receive a time-limited quote from a synthetic AED fare catalogue. A separate operator action records explicit quote acceptance before the order becomes eligible for payment.
- **Payment verification and duplicate prevention.** The API verifies signed sandbox payment events and checks that the amount and currency match the accepted quote. It records success or failure and recognizes a repeated event without queuing another booking. A failed payment can return to pending after the quote is reaccepted, while a verified late payment is routed to recovery.
- **Booking and recovery.** A background worker processes the booking after verified payment. The simulated supplier either returns a confirmation reference or sends the paid order to recovery. The dashboard surfaces the paid amount until the booking is confirmed.

### Dashboard, CRM, and security

- **Custom operations dashboard.** The app's FastAPI dashboard shows lead counts, confirmed bookings, conversion rates, booked value, and paid-but-unconfirmed exposure by campaign. It also shows the prioritized sales queue with routes, stages, assignments, and scheduled follow-ups.
- **Optional Zoho CRM or HubSpot contact sync.** The worker can create or update contacts through either CRM adapter. The default mock adapter keeps the demo self-contained. The live CRM integrations require provider credentials and validation, and the dashboard is built into this project.
- **Security and audit trail.** Operator endpoints require an operator key. Inbound lead and payment events use HMAC signatures, timestamp checks, payload validation, and replay detection. SQL stores transaction state and audit events, and the outbox lets the worker process queued actions with retries.

The sandbox simulates ad enquiries, message delivery, payment events, and supplier bookings. Connecting live ad platforms, messaging channels, payment providers, and booking suppliers requires provider-specific integration work.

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
