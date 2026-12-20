"""Optional Web Push delivery for consented local updates. No external calls without explicit configuration."""
import asyncio
import base64
import json
import os
import time
from urllib.parse import urlsplit
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
from requests import Session
from pywebpush import webpush, WebPushException
from .accounts import citizen_alias
from .cases import connection, digest
from .operations import Form

router=APIRouter(prefix="/api/citizen/local",tags=["Web Push"])
HOSTS={"fcm.googleapis.com","updates.push.services.mozilla.com","web.push.apple.com"}

def public_key():
    if os.getenv("TRIVENI_WEB_PUSH_ENABLED")=="1" and os.getenv("TRIVENI_VAPID_PRIVATE_KEY") and os.getenv("TRIVENI_VAPID_SUBJECT"):
        return os.getenv("TRIVENI_VAPID_PUBLIC_KEY") or None
    return None

class DeviceKeys(Form):
    p256dh:str=Field(min_length=86,max_length=90,pattern=r"^[A-Za-z0-9_-]+=*$")
    auth:str=Field(min_length=22,max_length=24,pattern=r"^[A-Za-z0-9_-]+=*$")

class Device(Form):
    endpoint:str=Field(min_length=20,max_length=2048)
    keys:DeviceKeys
    receipt_updates:bool=True

@router.post("/push")
def enroll(body:Device,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        if not public_key():raise HTTPException(503,"Background push is not configured here.")
        url=urlsplit(body.endpoint)
        if url.scheme!="https" or url.netloc not in HOSTS or not url.path.strip("/") or url.fragment:
            raise HTTPException(422,"Unsupported push service.")
        try:
            if len(base64.urlsafe_b64decode(body.keys.auth+"=="))!=16 or len(base64.urlsafe_b64decode(body.keys.p256dh+"=="))!=65:
                raise ValueError()
        except ValueError as exc:raise HTTPException(422,"Invalid device subscription.") from exc
        session=digest(authorization[7:])
        db.execute("""DELETE FROM local_push_devices WHERE session IN
                      (SELECT hash FROM citizen_sessions WHERE expires<=?)""",(time.time(),))
        existing=db.execute("""SELECT s.alias FROM local_push_devices d JOIN citizen_sessions s ON s.hash=d.session
                              WHERE d.endpoint=?""",(body.endpoint,)).fetchone()
        if existing and existing[0]!=alias:raise HTTPException(409,"Release the previous device subscription first.")
        if not existing and db.execute("""SELECT count(*) FROM local_push_devices d JOIN citizen_sessions s
                ON s.hash=d.session WHERE s.alias=?""",(alias,)).fetchone()[0]>=8:raise HTTPException(409,"Device limit reached.")
        db.execute("""INSERT INTO local_push_devices VALUES(?,?,?) ON CONFLICT(endpoint) DO UPDATE SET
                      session=excluded.session,keys_json=excluded.keys_json""",(body.endpoint,session,body.keys.model_dump_json()))
        if body.receipt_updates:db.execute("INSERT OR IGNORE INTO receipt_push_devices VALUES(?)",(body.endpoint,))
        else:db.execute("DELETE FROM receipt_push_devices WHERE endpoint=?",(body.endpoint,))
    return {"subscribed":True}

class Endpoint(Form):
    endpoint:str=Field(min_length=20,max_length=2048)

@router.post("/push/status")
def device_status(body:Endpoint,authorization:str=Header(default="")):
    with connection() as db:
        citizen_alias(db,authorization)
        row=db.execute("""SELECT 1 FROM local_push_devices WHERE endpoint=? AND session=?""",
                       (body.endpoint,digest(authorization[7:]))).fetchone()
    return {"subscribed":bool(row)}

@router.post("/push/remove")
def remove(body:Endpoint,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        db.execute("""DELETE FROM local_push_devices WHERE endpoint=? AND session IN
                   (SELECT hash FROM citizen_sessions WHERE alias=?)""",(body.endpoint,alias))
    return {"subscribed":False}

class DirectSession(Session):
    def request(self,*args,**kwargs):
        kwargs["allow_redirects"]=False
        return super().request(*args,**kwargs)

def deliver_one():
    if not public_key():return False
    with connection(True) as db:
        now=time.time()
        row=db.execute("""SELECT j.notice AS job,j.endpoint,j.attempts,d.keys_json,n.issue AS target,s.expires,i.visible,p.enabled,
              'local' kind,j.next_at,
              (n.locality=i.locality AND p.locality=i.locality AND n.alias=s.alias) relevant
              FROM local_push_jobs j JOIN local_push_devices d ON d.endpoint=j.endpoint JOIN citizen_sessions s ON s.hash=d.session
              JOIN local_notices n ON n.id=j.notice JOIN local_issues i ON i.id=n.issue LEFT JOIN local_preferences p ON p.alias=n.alias
              WHERE j.state IN ('pending','sending') AND j.next_at<=?
              UNION ALL
              SELECT j.event,j.endpoint,j.attempts,d.keys_json,coalesce(t.parent,l.case_id),s.expires,1,1,'receipt',j.next_at,
                (w.alias=s.alias AND j.alias=s.alias) FROM receipt_push_jobs j JOIN triage_log l ON l.seq=j.event
              LEFT JOIN child_tickets t ON t.child=l.case_id LEFT JOIN citizen_wallet w ON w.case_id=coalesce(t.parent,l.case_id)
              JOIN local_push_devices d ON d.endpoint=j.endpoint JOIN citizen_sessions s ON s.hash=d.session
              WHERE j.state IN ('pending','sending') AND j.next_at<=? ORDER BY next_at,job LIMIT 1""",(now,now)).fetchone()
        if not row:return False
        table,field=("receipt_push_jobs","event") if row["kind"]=="receipt" else ("local_push_jobs","notice")
        where=f" WHERE {field}=? AND endpoint=?"
        key=(row["job"],row["endpoint"])
        if row["expires"]<=now or not all(row[k] for k in ("visible","enabled","relevant")):
            db.execute(f"UPDATE {table} SET state='cancelled'"+where,key)
            return True
        db.execute(f"UPDATE {table} SET state='sending',attempts=attempts+1,next_at=?"+where,(now+60,*key))
    code=0
    try:
        with DirectSession() as session:
            result=webpush({"endpoint":row["endpoint"],"keys":json.loads(row["keys_json"])},
                json.dumps({"receipt" if row["kind"]=="receipt" else "issue":row["target"],"notice":row["job"]}),vapid_private_key=os.environ["TRIVENI_VAPID_PRIVATE_KEY"],
                vapid_claims={"sub":os.environ["TRIVENI_VAPID_SUBJECT"]},ttl=300,timeout=8,requests_session=session)
            code=result.status_code
    except WebPushException as exc:
        code=exc.response.status_code if exc.response is not None else 0
    except Exception:
        pass
    with connection(True) as db:
        if code in (404,410):db.execute("DELETE FROM local_push_devices WHERE endpoint=?",(row["endpoint"],))
        else:
            state="provider_accepted" if 200<=code<300 else "failed" if row["attempts"]>=3 else "pending"
            db.execute(f"UPDATE {table} SET state=?,next_at=?"+where,(state,time.time()+30*2**row["attempts"],*key))
    return True

async def worker():
    while True:
        try:sent=await asyncio.to_thread(deliver_one)
        except Exception:sent=False
        await asyncio.sleep(.25 if sent else 4)
