# Automated Booking from Lead Generations

**Customer enquiry automation and sales conversion for travel businesses**

A Google or Meta lead can be ready to book, comparing options, or asking for support. This project handles the first enquiry, uses returning-customer context to prepare a reply, and chooses the next step. Ready buyers can move toward a quote and booking. Other prospects can get a consent-based follow-up, and enquiries that need a person go to an agent queue.

**Zoho CRM is the sales workspace, and a deployed Zoho Zia Agent drafts customer responses.** Python and FastAPI validate enquiries and manage transaction rules. PostgreSQL keeps payment and booking state, plus a retryable queue for Zoho updates and Zia Agent requests.

## How the workflow works

| Step | What happens |
| --- | --- |
| Capture enquiries | Accept a signed, normalized lead event with the source campaign. Use the same intake API for Google and Meta test events. Reject invalid signatures and conflicting event IDs. Live ad forms need provider-specific connectors. |
| Respond and qualify | Look up the customer by email, recognize returning customers, classify the enquiry, and send the enquiry context to the configured Zoho Zia Agent to draft a contextual reply. The sandbox simulates message delivery. Connect an approved messaging channel to send responses to customers. |
| Build the relationship | Schedule eligible follow-ups with customer consent. Prospects who are still considering options can get a check-in that keeps the conversation open for a future sale. Opt-outs clear the follow-up date and are synced to Zoho. |
| Prioritize and assign | Rank enquiries using intent, urgency, budget confirmation, and returning-customer status. Sync the score and queue to Zoho. Use a descending priority view and native rules to assign ownership to a sales or support agent. |
| Schedule agent follow-ups | Sync the follow-up date and consent to Zoho. Configure a native date-based workflow to create a task for the lead owner, and check consent and the current stage before it runs. |
| Quote and verify payment | Create an expiring quote for eligible ready-to-buy enquiries. Record acceptance separately, then verify the payment event signature, amount, and currency. Track failures and reject duplicate or conflicting payment events. |
| Confirm bookings and handle failures | Queue a booking only after verified payment. Write booking confirmation or recovery status to Zoho. A paid order with a supplier failure, or a verified late payment, goes to recovery for reconciliation. |
| Review outcomes | Use native Zoho views and reports to see enquiry stage and booking outcomes by campaign, rank open leads, and review recovery cases. |

## Connect a Zoho CRM sandbox

1. In **Leads**, create the fields below with the exact API names. Configure **External_Enquiry_ID** as a unique text field. The worker upserts by enquiry ID, which keeps retries idempotent while preserving separate enquiries from returning customers. Review any organization-level email deduplication and additional mandatory layout fields before enabling sync.

   | Field type | API names |
   | --- | --- |
   | Text | `External_Enquiry_ID`, `Enquiry_Source`, `Ad_Campaign`, `Travel_Route`, `Enquiry_Stage`, `Sales_Queue`, `Payment_State`, `Booking_State`, `Booking_Reference` |
   | Number | `Priority_Score` |
   | Date/time | `Follow_Up_At` |
   | Checkbox | `Follow_Up_Consent` |

2. Set `CRM_PROVIDER=zoho`, `ZOHO_API_DOMAIN` to the correct regional API domain, and configure the Zoho OAuth client and refresh token under [Connect a Zoho Zia Agent](#connect-a-zoho-zia-agent). The grant needs CRM Leads create and update scopes as well as the agent trigger scope. Zoho receives the standard lead name, email, and company fields as well as the fields above.
3. Create views for **Open enquiries**, **Priority sales**, and **Recovery**. Sort the priority view by `Priority_Score` descending. Use field-change workflows to assign owners from `Sales_Queue`, schedule tasks for eligible records with `Follow_Up_Consent` and `Follow_Up_At`, and alert agents when `Enquiry_Stage` enters `recovery`. Gate actions on relevant field changes so repeated syncs do not create repeated tasks. Test cancellation or rescheduling on opt-out, stage change, and follow-up date change.
4. After testing the rules in Zoho, set `ZOHO_TRIGGER_WORKFLOWS=true` to enable workflow triggers on upserts. Validate routing, timing, task ownership, and campaign reports in your Zoho organization. The repository supplies the API mapping. Zoho users, layouts, views, reports, and workflow rules are configured in the organization.

[Zoho CRM v8 upsert documentation](https://www.zoho.com/crm/developer/docs/api/v8/upsert-records.html)

## Connect a Zoho Zia Agent

Create, deploy, and test a customer response agent in the Zoho Zia Agents portal, then connect that portal to your Zoho CRM organization. Give the agent clear reply guidelines and tools for the actions it is allowed to take. The app calls the deployed Agent API for a draft response after the lead is synced to Zoho. The current integration supplies the customer name, source, route, lead stage, and original enquiry. It does not grant the agent authority to confirm a payment or booking. Keep customer replies behind a reviewed messaging connector until your response policies and agent behavior are validated.

Configure the following environment variables using the agent's **Integrate** details and a Zoho OAuth client. The OAuth grant must include the `ZiaAgents.agents.TRIGGER` scope. Refresh tokens stay in the server environment. The app requests a short-lived access token for CRM and agent API calls.

| Variable | Purpose |
| --- | --- |
| `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN` | OAuth client and refresh token |
| `ZOHO_OAUTH_DOMAIN` | Accounts domain for the Zoho data center |
| `ZOHO_AGENT_ORG_ID` | Zia Agents organization ID |
| `ZOHO_AGENT_ID`, `ZOHO_AGENT_VERSION_ID` | Deployed agent and version IDs |
| `ZOHO_AGENT_API_URL` | Agent API endpoint, defaults to Zoho's query endpoint |
| `ZOHO_AGENT_SYSTEM_ARGS` | Optional JSON arguments for tools configured on the agent |

Set `CRM_PROVIDER=zoho` and configure the Zoho Leads fields above. Lead intake queues the CRM sync first, then invokes the configured Zia Agent. The generated draft is stored with the lead and queued for the reply adapter. The included reply adapter only records a simulated delivery. Connect your approved email, chat, or messaging service before enabling customer-facing sending.

[Zoho Zia Agents API reference](https://www.zoho.com/agents/resources/help/developer-documentation/api-reference.html) · [Authentication and OAuth scopes](https://www.zoho.com/agents/resources/help/developer-documentation/api-overview-and-authentication.html)

## Run the sandbox

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
# Repeat for each of OPERATOR_KEY, LEAD_SECRET, and PAYMENT_SECRET, then add them to .env.
docker compose up --build
```

Open Swagger at http://127.0.0.1:8000/docs. In another terminal, install `requirements.txt`, source `.env`, and run `python -m scripts.demo`. The script sends two synthetic ready-to-buy enquiries through auto-quotation, signed sandbox payments, replay checks, and booking confirmation or recovery. The default `CRM_PROVIDER=disabled` runs entirely locally. Set up a Zoho sandbox as described above to view the synced records.

Ad enquiries, reply delivery, payments, and supplier bookings are simulated in this demo. The Zoho agent connector makes real API calls when configured with a deployed agent and OAuth credentials. Live customer messaging, ad intake, payment processing, and booking still require provider connections. Optional LLM classification requires an approved, redacted input path.

The operator API exposes `/leads`, `/orders/{order_id}`, and a JSON campaign summary at `/dashboard`. These endpoints require an operator key. Run `python -m pytest -q` for regression tests.

## Documentation

- [Architecture and integration checklist](docs/ARCHITECTURE.md)
- [Security and failure handling](docs/SECURITY.md)
- [Zoho vs HubSpot budget comparison](docs/BUDGET.md)
