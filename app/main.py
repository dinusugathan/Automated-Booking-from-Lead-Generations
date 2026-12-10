import json, uuid, re, os
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Literal
from fastapi import FastAPI, Header, HTTPException, Request, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict, ValidationError
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from .db import Session, Customer, Lead, Order, Event, Audit, Outbox, init, now
from .security import verify, operator, digest, secret
from .intelligence import classify, assess

PRICES = {"DXB-LHR":250000,"DXB-DEL":85000,"DXB-BOM":90000}

def uid(): return str(uuid.uuid4())

@asynccontextmanager
async def lifespan(app):
    for name in ("OPERATOR_KEY","LEAD_SECRET","PAYMENT_SECRET"):
        secret(name)
    init()
    yield

app = FastAPI(title="Lead-to-Revenue | Sandbox", lifespan=lifespan)

@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse(status_code=409, content={"detail":"Concurrent or duplicate write; retry safely"})

def auth(x_operator_key: str = Header(default="")):
    operator(x_operator_key)

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Enquiry(Strict):
    event_id: str = Field(min_length=1,max_length=100)
    source: Literal["google","meta","website"]
    campaign: str = Field(min_length=1,max_length=100)
    email: str = Field(min_length=3,max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    name: str = Field(min_length=1,max_length=100)
    route: str = Field(pattern=r"^[A-Z]{3}-[A-Z]{3}$")
    message: str = Field(min_length=1,max_length=2000)
    consent: bool = False
    urgent: bool = False
    budget_confirmed: bool = False

class Accept(Strict):
    order_id: str = Field(min_length=36,max_length=36)

class Payment(Strict):
    event_id: str = Field(min_length=1,max_length=100)
    order_id: str = Field(min_length=36,max_length=36)
    reference: str = Field(min_length=1,max_length=100)
    amount: int = Field(gt=0,le=10000000)
    currency: Literal["AED"]
    status: Literal["succeeded","failed"]

async def signed(request, name, timestamp, signature, schema):
    # Enforce a small body limit while streaming, before parsing.
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>16384:
            raise HTTPException(413,"Payload too large")
    body = bytes(raw)
    verify(name,timestamp,signature,body)
    try:
        return schema.model_validate_json(body), digest(body)
    except ValidationError:
        raise HTTPException(422,"Invalid event schema")

def seen(s, source, external, fingerprint):
    e = s.scalar(select(Event).where(Event.source==source,Event.external_id==external))
    if e and e.digest != fingerprint:
        raise HTTPException(409,"Conflicting event ID")
    return e

def emit(s, kind, lead, payload):
    s.add(Outbox(kind=kind,lead_id=lead.id,payload=json.dumps(payload)))

def audit(s, action, resource):
    s.add(Audit(action=action,resource_id=resource))

def lookup(s, model, id, lock=False):
    q = select(model).where(model.id==id)
    obj = s.scalar(q.with_for_update() if lock else q)
    if not obj:
        raise HTTPException(404,"Not found")
    return obj

@app.get("/health")
def health(): return {"status":"ok","mode":"sandbox"}

@app.post("/events/lead")
async def ingest(request: Request,x_timestamp: str=Header(default=""),x_signature: str=Header(default="")):
    e, fp = await signed(request,"LEAD_SECRET",x_timestamp,x_signature,Enquiry)
    with Session.begin() as s:
        old = seen(s,e.source,e.event_id,fp)
        if old:
            return {"lead_id":old.resource_id,"duplicate":True}
        email=e.email.strip().lower()
        c=s.scalar(select(Customer).where(Customer.email==email).with_for_update())
        returning = bool(c)
        if not c:
            c=Customer(id=uid(),email=email,name=e.name,consent=e.consent)
            s.add(c); s.flush()
        else:
            # Never re-subscribe existing opted-out customers from an ordinary enquiry.
            c.consent=c.consent and e.consent
        intent=classify(e.message)
        score,stage,agent,reply=assess(intent,returning,e.urgent,e.budget_confirmed)
        l=Lead(id=uid(),customer_id=c.id,source=e.source,campaign=e.campaign,route=e.route,
               score=score,stage=stage,assigned=agent,reply=reply,
               message=e.message,
               follow_at=now()+timedelta(hours=2 if score>=70 else 24) if c.consent and stage!="human_review" else None)
        s.add(l); s.flush()
        s.add(Event(source=e.source,external_id=e.event_id,digest=fp,resource_id=l.id))
        order_id=None
        # Automatic sandbox quote uses fixed catalogue only. It does not authorize payment.
        if intent=="ready" and score>=70 and l.route in PRICES:
            o=Order(id=uid(),lead_id=l.id,amount=PRICES[l.route],expires=now()+timedelta(minutes=30))
            s.add(o); s.flush()
            l.stage="quoted"; stage=l.stage; order_id=o.id
            reply += f" Illustrative fare: AED {o.amount/100:.2f}, valid for 30 minutes. Please confirm acceptance."
            l.reply=reply
            audit(s,"auto_quote_created",o.id)
        invoke_agent = (
            os.getenv("CRM_PROVIDER") == "zoho"
            and os.getenv("ZOHO_AGENT_ID")
            and stage != "human_review"
        )
        emit(s,"crm_lead",l,{"invoke_agent": bool(invoke_agent)})
        if not invoke_agent and stage != "human_review":
            emit(s,"reply",l,{"message":reply})
        audit(s,"lead_received",l.id)
        return {"lead_id":l.id,"priority":score,"stage":stage,"reply":reply,"assigned":agent,"order_id":order_id}

@app.post("/leads/{lead_id}/quote",dependencies=[Depends(auth)])
def quote(lead_id: str, simulate_failure: bool=False):
    # Synthetic price catalogue. Never use it for a real sale.
    prices=PRICES
    with Session.begin() as s:
        l=lookup(s,Lead,lead_id,True)
        if l.stage not in {"qualified","engaged","quoted"}:
            raise HTTPException(409,"Lead is not eligible for quotation")
        o=s.scalar(select(Order).where(Order.lead_id==l.id))
        if not o:
            if l.route not in prices: raise HTTPException(409,"No demo fare")
            o=Order(id=uid(),lead_id=l.id,amount=prices[l.route],expires=now()+timedelta(minutes=30),fail_demo=simulate_failure)
            s.add(o); s.flush()
            l.stage="quoted"
            audit(s,"quote_created",o.id)
            emit(s,"crm_lead",l,{})
        if simulate_failure:
            o.fail_demo=True
        return {"order_id":o.id,"amount_fils":o.amount,"currency":o.currency,"expires_utc":o.expires.isoformat()+"Z"}

@app.post("/orders/accept",dependencies=[Depends(auth)])
def accept(e: Accept):
    # Trusted operator/gateway must independently verify customer's explicit acceptance.
    with Session.begin() as s:
        o=lookup(s,Order,e.order_id,True)
        l=lookup(s,Lead,o.lead_id,True)
        if o.payment not in {"pending","failed"} or o.expires<=now() or l.stage not in {"quoted","awaiting_payment"}:
            raise HTTPException(409,"Quote unavailable")
        if l.stage=="quoted" or o.payment=="failed":
            o.payment="pending"
            l.stage="awaiting_payment"
            emit(s,"reply",l,{"message":"Quotation accepted. Sandbox payment is pending."})
            audit(s,"quote_accepted",o.id)
            emit(s,"crm_lead",l,{})
        return {"order_id":o.id,"mode":"sandbox","checkout":"/docs","amount_fils":o.amount}

@app.post("/events/payment")
async def payment(request: Request,x_timestamp: str=Header(default=""),x_signature: str=Header(default="")):
    e,fp=await signed(request,"PAYMENT_SECRET",x_timestamp,x_signature,Payment)
    with Session.begin() as s:
        old=seen(s,"payment",e.event_id,fp)
        if old: return {"duplicate":True,"order_id":old.resource_id}
        o=lookup(s,Order,e.order_id,True)
        l=lookup(s,Lead,o.lead_id,True)
        if e.amount!=o.amount or e.currency!=o.currency:
            raise HTTPException(409,"Payment amount or currency mismatch")
        if o.payment=="succeeded":
            if e.status!="succeeded" or e.reference!=o.provider_ref:
                raise HTTPException(409,"Payment conflict; reconcile manually")
        elif l.stage!="awaiting_payment":
            raise HTTPException(409,"No authorized checkout")
        elif e.status=="failed":
            o.payment="failed"
            emit(s,"reply",l,{"message":"Payment failed. Please contact us to retry securely."})
            audit(s,"payment_failed",o.id)
        else:
            o.payment="succeeded"; o.provider_ref=e.reference
            l.follow_at=None
            if o.expires<=now():
                o.booking="review"; l.stage="recovery"
                emit(s,"reply",l,{"message":"Payment received after quote expiry. A specialist will reconcile it."})
            else:
                o.booking="queued"; l.stage="booking_pending"
                emit(s,"book",l,{"order_id":o.id})
            audit(s,"payment_verified_demo",o.id)
        emit(s,"crm_lead",l,{})
        s.add(Event(source="payment",external_id=e.event_id,digest=fp,resource_id=o.id))
        return {"order_id":o.id,"payment":o.payment,"booking":o.booking}

@app.post("/customers/{customer_id}/opt-out",dependencies=[Depends(auth)])
def opt_out(customer_id: str):
    with Session.begin() as s:
        c=lookup(s,Customer,customer_id,True); c.consent=False
        for l in s.scalars(select(Lead).where(Lead.customer_id==c.id)):
            l.follow_at=None
            emit(s,"crm_lead",l,{})
        audit(s,"opt_out",c.id)
    return {"status":"opted_out"}

@app.get("/leads",dependencies=[Depends(auth)])
def leads():
    with Session() as s:
        return [{"id":l.id,"customer_id":l.customer_id,"source":l.source,"campaign":l.campaign,"route":l.route,
                 "score":l.score,"stage":l.stage,"assigned":l.assigned,"follow_at":l.follow_at,"reply":l.reply}
                for l in s.scalars(select(Lead).order_by(Lead.score.desc()).limit(100))]

@app.get("/orders/{order_id}",dependencies=[Depends(auth)])
def order(order_id: str):
    with Session() as s:
        o=lookup(s,Order,order_id)
        return {"id":o.id,"payment":o.payment,"booking":o.booking,"booking_ref":o.booking_ref,"amount_fils":o.amount}

@app.get("/dashboard",dependencies=[Depends(auth)])
def dashboard():
    with Session() as s:
        rows=[]
        for source,campaign in s.execute(select(Lead.source,Lead.campaign).distinct()):
            ls=list(s.scalars(select(Lead).where(Lead.source==source,Lead.campaign==campaign)))
            orders=list(s.scalars(select(Order).join(Lead).where(Lead.source==source,Lead.campaign==campaign)))
            confirmed=[o for o in orders if o.booking=="confirmed"]
            rows.append({"source":source,"campaign":campaign,"leads":len(ls),"confirmed":len(confirmed),
                         "conversion_rate":len(confirmed)/len(ls),"booked_value_aed":sum(o.amount for o in confirmed)/100,
                         "paid_unconfirmed_aed":sum(o.amount for o in orders if o.payment=="succeeded" and o.booking!="confirmed")/100})
        return {"campaigns":rows,"pending_notifications":s.scalar(select(func.count()).select_from(Outbox).where(Outbox.state=="pending"))}
