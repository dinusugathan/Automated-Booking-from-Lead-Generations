"""Run with local API; no real payments, bookings, or customer messages."""
import os, time, json, uuid
import httpx
from app.security import sign

base="http://127.0.0.1:8000"
headers={"X-Operator-Key":os.environ["OPERATOR_KEY"]}
def post(path,data=None):
    r=httpx.post(base+path,json=data,headers=headers); r.raise_for_status(); return r.json()
def event(path,data,key):
    body=json.dumps(data).encode(); t=str(int(time.time()))
    r=httpx.post(base+path,content=body,headers={"X-Timestamp":t,"X-Signature":sign(os.environ[key],t,body)})
    r.raise_for_status(); return r.json()

if __name__=="__main__":
    for source,route,fail in [("google","DXB-LHR",False),("meta","DXB-DEL",True)]:
        suffix=str(uuid.uuid4())
        l=event("/events/lead",{"event_id":suffix,"source":source,"campaign":"Winter demo","email":suffix+"@example.test","name":"Demo Customer","route":route,"message":"Ready to book a flight","consent":True,"urgent":True,"budget_confirmed":True},"LEAD_SECRET")
        q=post("/leads/"+l["lead_id"]+"/quote?simulate_failure="+str(fail).lower())
        print("Lead:",l,"Quote:",q)
        print(post("/orders/accept",{"order_id":q["order_id"]}))
        p={"event_id":str(uuid.uuid4()),"order_id":q["order_id"],"reference":"demo-"+suffix,"amount":q["amount_fils"],"currency":"AED","status":"succeeded"}
        print(event("/events/payment",p,"PAYMENT_SECRET"))
        print("Replay:",event("/events/payment",p,"PAYMENT_SECRET"))
    time.sleep(3)
    r=httpx.get(base+"/dashboard",headers=headers); r.raise_for_status(); print(json.dumps(r.json(),indent=2))
