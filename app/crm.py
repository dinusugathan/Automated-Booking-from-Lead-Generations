"""CRM contacts adapter. Only contact upserts are live-capable; deals/status mapping is a deployment task."""
import os
import httpx

def sync_contact(customer):
    provider = os.getenv("CRM_PROVIDER","mock")
    if provider == "mock":
        return
    token = os.environ["CRM_TOKEN"]
    if provider == "zoho":
        domain = os.getenv("ZOHO_API_DOMAIN","https://www.zohoapis.com")
        if domain not in {"https://www.zohoapis.com","https://www.zohoapis.eu","https://www.zohoapis.in","https://www.zohoapis.com.au","https://www.zohoapis.ae","https://www.zohoapis.ca","https://www.zohoapis.jp"}:
            raise ValueError("Unsupported Zoho domain")
        response = httpx.post(domain + "/crm/v8/Contacts/upsert",
            headers={"Authorization":"Zoho-oauthtoken " + token},
            json={"data":[{"Email":customer.email,"Last_Name":customer.name}],
                  "duplicate_check_fields":["Email"],"trigger":[]}, timeout=10)
        response.raise_for_status()
        if response.json()["data"][0]["status"] != "success":
            raise ValueError("Zoho rejected contact")
    elif provider == "hubspot":
        response = httpx.post("https://api.hubapi.com/crm/v3/objects/contacts/batch/upsert",
            headers={"Authorization":"Bearer " + token},
            json={"inputs":[{"id":customer.email,"idProperty":"email",
                             "properties":{"email":customer.email,"firstname":customer.name}}]}, timeout=10)
        response.raise_for_status()
        if response.status_code != 200 or response.json().get("errors"):
            raise ValueError("HubSpot rejected contact")
    else:
        raise ValueError("Unknown CRM provider")
