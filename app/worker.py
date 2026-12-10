"""Postgres outbox worker. External customer replies are simulated, never sent."""
import json, os, time, logging
from datetime import timedelta
from sqlalchemy import select
from .db import Session, Lead, Customer, Order, Outbox, Audit, init, now
from .crm import generate_customer_reply, sync_lead

logger = logging.getLogger(__name__)

def tick():
    with Session.begin() as s:
        # Single worker recommended for sandbox; PostgreSQL row locks protect jobs.
        job=s.scalar(select(Outbox).where(Outbox.state=="pending",Outbox.available<=now())
                     .order_by(Outbox.id).limit(1).with_for_update(skip_locked=True))
        if job:
            l=s.get(Lead,job.lead_id)
            try:
                if job.kind in {"crm_lead", "crm_contact"}:
                    l = s.scalar(select(Lead).where(Lead.id == l.id).with_for_update().execution_options(populate_existing=True))
                    customer = s.get(Customer, l.customer_id)
                    order = s.scalar(select(Order).where(Order.lead_id == l.id))
                    sync_lead(customer, l, order)
                    if job.kind == "crm_lead" and json.loads(job.payload).get("invoke_agent"):
                        s.add(Outbox(kind="zoho_agent_reply", lead_id=l.id, payload="{}"))
                elif job.kind == "zoho_agent_reply":
                    customer = s.get(Customer, l.customer_id)
                    l.reply = generate_customer_reply(customer, l)
                    s.add(Outbox(kind="reply", lead_id=l.id,
                                 payload=json.dumps({"message": l.reply})))
                    s.add(Outbox(kind="crm_lead", lead_id=l.id, payload="{}"))
                elif job.kind=="book":
                    o=s.scalar(select(Order).where(Order.id==json.loads(job.payload)["order_id"]).with_for_update())
                    if o.payment=="succeeded" and o.booking=="queued":
                        # Synthetic supplier: deterministic booking reference; no real API call.
                        if o.fail_demo:
                            o.booking="failed"; l.stage="recovery"
                            msg="Booking could not be confirmed. A specialist will reconcile payment and arrange recovery."
                        else:
                            o.booking="confirmed"; o.booking_ref="DEMO-"+o.id; l.stage="won"
                            msg="Sandbox booking confirmed: "+o.booking_ref
                        s.add(Outbox(kind="reply",lead_id=l.id,payload=json.dumps({"message":msg})))
                        s.add(Audit(action="booking_"+o.booking,resource_id=o.id))
                        s.add(Outbox(kind="crm_lead", lead_id=l.id, payload="{}"))
                elif job.kind=="followup":
                    c=s.get(Customer,l.customer_id)
                    if not c.consent or l.stage not in {"engaged","qualified","quoted","awaiting_payment"}:
                        job.state="cancelled"
                        return True
                elif job.kind!="reply":
                    raise ValueError("Unknown outbox job")
                # A completed reply/followup is a simulated delivery record only.
                job.state="done"
            except Exception:
                logger.exception("Outbox job %s (%s) failed", job.id, job.kind)
                job.attempts+=1
                job.state="dead" if job.attempts>=5 else "pending"
                job.available=now()+timedelta(seconds=2**job.attempts)
            return True
        if os.getenv("CRM_PROVIDER") == "zoho":
            # Zoho rules schedule agent tasks from the projected follow-up date.
            return False
        l=s.scalar(select(Lead).where(Lead.follow_at<=now()).limit(1).with_for_update(skip_locked=True))
        if l:
            c=s.get(Customer,l.customer_id)
            if c.consent and l.stage in {"engaged","qualified","quoted","awaiting_payment"}:
                s.add(Outbox(kind="followup",lead_id=l.id,payload=json.dumps({"message":"Can we help with your travel enquiry?"})))
            l.follow_at=None
            return True
    return False

if __name__=="__main__":
    # Wait for initial schema creation if worker starts before API.
    for i in range(15):
        try:
            init(); break
        except Exception:
            if i==14: raise
            time.sleep(2)
    while True:
        if not tick(): time.sleep(1)
