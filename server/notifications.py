"""Durable internal notifications with optional authorized SMTP delivery."""
import asyncio
from email.message import EmailMessage
import json
import os
import smtplib
import ssl
import time
from uuid import uuid4
from fastapi import APIRouter, Header, HTTPException
from .cases import allowed, audit, connection, row_for, scoped, staff

router=APIRouter(prefix="/api/officer/notifications")
EVENTS={"department_recommended","department_transferred","officer_assigned","emergency_escalated","issue_escalated",
        "complaint_reopened","citizen_update","resolution_submitted","inspection_assigned","child_ticket_created"}

def enqueue(db,cid,action,key,fields):
    if action not in EVENTS:return
    row=row_for(db,cid);d=json.loads(row["current"] or "{}");target=d.get("suggested_department")
    if isinstance(fields.get("decision"),dict):target=fields["decision"].get("department") or target
    if action=="child_ticket_created":target=fields.get("decision")
    db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created) VALUES(?,?,?,?,?)",
               (cid,target,action,key,time.time()))

def deliver():
    now=time.time()
    with connection(True) as db:
        item=db.execute("""SELECT * FROM notification_outbox WHERE state IN ('pending','retry','sending')
                  AND next_at<=? ORDER BY id LIMIT 1""",(now,)).fetchone()
        if not item:return False
        lease=uuid4().hex
        db.execute("UPDATE notification_outbox SET state='sending',attempts=attempts+1,next_at=?,lease=? WHERE id=?",
                   (now+90,lease,item["id"]))
    state="sandbox_delivered"
    try:
        if os.getenv("TRIVENI_SMTP_HOST"):
            approved=json.loads(os.getenv("TRIVENI_APPROVED_DESK_EMAILS") or "{}")
            recipient=approved.get(item["department"]) or os.getenv("TRIVENI_SMTP_SANDBOX_TO")
            if not recipient:raise ValueError("No approved recipient")
            msg=EmailMessage()
            msg["Subject"]="TRIVENI · department workspace update"
            msg["To"]=recipient
            msg["From"]=os.environ["TRIVENI_SMTP_FROM"]
            msg["Message-ID"]="<"+item["case_id"]+"."+str(item["id"])+"@triveni.invalid>"
            msg.set_content("Event: "+item["event"]+"\nCase: "+item["case_id"]+"\nWorkspace: "+
                            os.environ["TRIVENI_PUBLIC_ORIGIN"].rstrip("/")+"/#desk/"+item["case_id"])
            with smtplib.SMTP(os.environ["TRIVENI_SMTP_HOST"],int(os.getenv("TRIVENI_SMTP_PORT","587")),timeout=8) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                if os.getenv("TRIVENI_SMTP_USER"):smtp.login(os.environ["TRIVENI_SMTP_USER"],os.environ["TRIVENI_SMTP_PASSWORD"])
                smtp.send_message(msg)
            state="smtp_accepted"
    except (OSError,smtplib.SMTPException,ValueError,KeyError):
        state="failed" if item["attempts"]>=4 else "retry"
    with connection(True) as db:
        if db.execute("UPDATE notification_outbox SET state=?,next_at=?,lease=NULL WHERE id=? AND lease=?",
                  (state,time.time()+min(3600,30*2**item["attempts"]),item["id"],lease)).rowcount:
            audit(db,item["case_id"],"notification_delivery","system",decision=state,evidence_refs=["notification:"+str(item["id"])])
    return True

def reminders():
    from .governance import inbox
    with connection(True) as db:
        for r in inbox(db,"reviewer"):
            if r["first_review"] or not r["review_due"] or r["status"] in {"verified","rejected"}:continue
            remaining=r["review_due"]-time.time()
            if remaining>3600:continue
            event="overdue_review" if remaining<=0 else "sla_review_reminder"
            db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created) VALUES(?,?,?,?,?)",
                    (r["cases"][0],r["department"],event,event+"/"+r["incident_id"]+"/"+str(r["review_due"]),time.time()))

async def worker():
    next_check=0
    while True:
        try:
            if time.time()>=next_check:
                await asyncio.to_thread(reminders)
                next_check=time.time()+300
            for _ in range(20):
                if not await asyncio.to_thread(deliver):break
        except Exception:
            # A transient storage outage leaves the lease retriable.
            pass
        await asyncio.sleep(15)

@router.get("")
def list_notifications(authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        result=[]
        for n in db.execute("SELECT id,case_id,department,event,created,state,ack FROM notification_outbox ORDER BY id DESC"):
            if allowed(actor,row_for(db,n["case_id"])):result.append(dict(n))
            if len(result)>=100:break
        return result

@router.post("/{nid}/ack")
def acknowledge(nid:int,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        n=db.execute("SELECT * FROM notification_outbox WHERE id=?",(nid,)).fetchone()
        if not n:raise HTTPException(404,"Notification unavailable.")
        scoped(actor,row_for(db,n["case_id"]))
        if n["ack"] is None:
            db.execute("UPDATE notification_outbox SET ack=? WHERE id=?",(time.time(),nid))
            audit(db,n["case_id"],"notification_acknowledged",actor,evidence_refs=["notification:"+str(nid)])
        return {"acknowledged":True}
