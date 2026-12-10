"""Publish the sales workflow state to the native Zoho CRM Leads module."""
import os
from datetime import timezone

import httpx

ZOHO_REGIONS = {"com", "eu", "in", "com.au", "ae", "ca", "jp", "com.cn"}


def sync_lead(customer, lead, order):
    provider = os.getenv("CRM_PROVIDER", "disabled")
    if provider in {"disabled", "mock"}:
        return
    if provider != "zoho":
        raise ValueError("Unsupported CRM provider")

    domain = os.getenv("ZOHO_API_DOMAIN", "https://www.zohoapis.com")
    if domain not in {f"https://www.zohoapis.{region}" for region in ZOHO_REGIONS}:
        raise ValueError("Unsupported Zoho domain")

    record = {
        "External_Enquiry_ID": lead.id,
        "Last_Name": customer.name[:80],
        "Email": customer.email,
        "Company": "Individual traveller",
        "Enquiry_Source": lead.source,
        "Ad_Campaign": lead.campaign,
        "Travel_Route": lead.route,
        "Priority_Score": lead.score,
        "Enquiry_Stage": lead.stage,
        "Sales_Queue": lead.assigned,
        "Follow_Up_At": (
            lead.follow_at.replace(tzinfo=timezone.utc).isoformat() if lead.follow_at else None
        ),
        "Follow_Up_Consent": customer.consent,
        "Payment_State": order.payment if order else None,
        "Booking_State": order.booking if order else None,
        "Booking_Reference": order.booking_ref if order else None,
    }
    trigger = ["workflow"] if os.getenv("ZOHO_TRIGGER_WORKFLOWS") == "true" else []
    response = httpx.post(
        f"{domain}/crm/v8/Leads/upsert",
        headers={"Authorization": f"Zoho-oauthtoken {os.environ['CRM_TOKEN']}"},
        json={
            "data": [record],
            "duplicate_check_fields": ["External_Enquiry_ID"],
            "trigger": trigger,
        },
        timeout=10,
    )
    response.raise_for_status()
    if response.json()["data"][0]["status"] != "success":
        raise ValueError("Zoho rejected the lead update")
