# Architecture and integration checklist

FastAPI classifies enquiries and runs the sales and transaction rules. PostgreSQL stores customer references, quote acceptance, verified payment state, booking outcomes, and outbox jobs. Zoho CRM provides the operator workspace, including native Leads views, owner routing, and date-based follow-up tasks configured in the organization.

```mermaid
flowchart TD
 A["Google and Meta enquiries"] --> B["Signed lead intake"]
 B --> C["Customer lookup and intent classification"]
 C --> D["Contextual reply and lead score"]
 D --> E["Zoho owner assignment and follow-up"]
 D --> F["Quote for a ready buyer"]
 F --> G["Verified payment"]
 G --> H["Booking worker"]
 H --> I["Confirmation or recovery"]
 I --> J["Zoho lead status update"]
```

## Integration checklist

1. Provision the Zoho Leads fields, views, and native workflow rules described in the [README](../README.md#connect-a-zoho-crm-sandbox). Test repeat updates, follow-up scheduling and opt-outs. Enable OAuth renewal for unattended workloads.
2. Verify ad provider events, fetch the lead through the provider API where required, preserve campaign attribution and consent, and normalize the input to the signed lead format.
3. Connect an approved messaging channel to deliver contextual replies. Confirm customer acceptance independently before checkout.
4. Verify live fares and inventory, then use provider-hosted checkout and validate payment status against the provider. Reconcile uncertain supplier outcomes before retrying bookings. Apply finance controls to refunds.
5. Monitor dead outbox jobs and reconcile Zoho projections against PostgreSQL. Keep payment and supplier outcomes authoritative in the transaction service. A CRM status edit cannot authorize a payment or booking.
6. Measure response times, lead-to-sale conversion, and booked value by campaign. Synthetic results demonstrate workflow behavior.

## Sandbox behavior

The sandbox accepts signed synthetic lead and payment events, prepares replies, scores leads, assigns queues, schedules consent-based follow-ups, and exercises booking success and recovery. The Zoho adapter projects those states to the Leads module once configured. The sandbox simulates message delivery and supplier outcomes.
