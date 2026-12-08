"""Durable internal notifications with optional authorized SMTP delivery."""
import asyncio
from email.message import EmailMessage
import json
import hashlib
import hmac
import os
import smtplib
import ssl
import time
from uuid import uuid4
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Literal
from .cases import allowed, audit, connection, row_for, staff

router=APIRouter(prefix="/api/officer/notifications")
EVENTS={"department_recommended","department_transferred","officer_assigned","emergency_escalated","issue_escalated",
        "message","community_observation","assistance_requested","complaint_reopened","citizen_update","resolution_submitted","inspection_assigned","child_ticket_created"}

def enqueue(db,cid,action,key,fields):
    from .twilio_wa import queue_update
    queue_update(db,cid,action,key)
    if action in {"status_updated","assignment_accepted","resolution_submitted","citizen_feedback_received","complaint_reopened","support_work_required","support_work_closed","assistance_requested","evidence_added","verification_review","officer_decision"}:
        from .briefs import capture
        capture(db,cid)
    rerouted=action=="officer_decision" and (fields.get("previous") or {}).get("department")!=(fields.get("decision") or {}).get("department")
    if not rerouted and action not in EVENTS|{"evidence_added","citizen_feedback_received"}:return
    row=row_for(db,cid);d=json.loads(row["current"] or "{}");target=d.get("suggested_department")
    if isinstance(fields.get("decision"),dict):target=fields["decision"].get("department") or target
    if action=="child_ticket_created":target=fields.get("decision")
    db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created) VALUES(?,?,?,?,?)",
               (cid,target,action,key,time.time()))
    if (rerouted or action in {"department_recommended","officer_assigned","department_transferred","child_ticket_created"}) and target:
        from .briefs import capture
        brief=capture(db,cid)
        if brief:
            db.execute("INSERT OR IGNORE INTO notice_briefs SELECT id,? FROM notification_outbox WHERE dedup=?",(brief["id"],key))

def deliver():
    now=time.time()
    with connection(True) as db:
        item=db.execute("""SELECT * FROM notification_outbox WHERE state IN ('pending','retry','sending')
                  AND next_at<=? ORDER BY id LIMIT 1""",(now,)).fetchone()
        if not item:return False
        if item["department"]:
            row=row_for(db,item["case_id"])
            primary=json.loads(row["current"] or "{}").get("suggested_department")
            supporting=db.execute("SELECT 1 FROM assistance WHERE incident_id=? AND department=? AND state IN ('requested','acknowledged')",(row["incident_id"],item["department"])).fetchone()
            if item["department"]!=primary and not supporting:
                db.execute("UPDATE notification_outbox SET state='superseded',lease=NULL WHERE id=?",(item["id"],))
                audit(db,item["case_id"],"notification_delivery","system",decision="superseded",evidence_refs=["notification:"+str(item["id"])])
                return True
        lease=uuid4().hex
        db.execute("UPDATE notification_outbox SET state='sending',attempts=attempts+1,next_at=?,lease=? WHERE id=?",
                   (now+90,lease,item["id"]))
    state="awaiting_email_configuration"
    try:
        with connection() as db:
            brief=db.execute("SELECT b.* FROM incident_briefs b JOIN notice_briefs n ON n.brief_id=b.id WHERE n.notice_id=?",(item["id"],)).fetchone()
        if brief:
            from .briefs import render
            if not brief["pdf"]:
                content=render(brief)
                with connection(True) as db:
                    db.execute("UPDATE incident_briefs SET pdf=? WHERE id=? AND pdf IS NULL",(content,brief["id"]))
        if os.getenv("TRIVENI_SMTP_HOST"):
            approved=json.loads(os.getenv("TRIVENI_APPROVED_DESK_EMAILS") or "{}")
            recipient=(approved.get(item["department"]) if os.getenv("TRIVENI_GOV_EMAIL_AUTHORIZED")=="1" else None) or os.getenv("TRIVENI_SMTP_SANDBOX_TO")
            if not recipient:raise ValueError("No approved recipient")
            msg=EmailMessage()
            msg["Subject"]="TRIVENI · department workspace update"
            msg["To"]=recipient
            msg["From"]=os.environ["TRIVENI_SMTP_FROM"]
            msg["Message-ID"]="<"+item["case_id"]+"."+str(item["id"])+"@triveni.invalid>"
            msg.set_content("Event: "+item["event"]+"\nCase: "+item["case_id"]+"\nWorkspace: "+
                            os.environ["TRIVENI_PUBLIC_ORIGIN"].rstrip("/")+"/#desk/"+item["case_id"])
            if brief:
                msg.add_attachment(render(brief,minimized=True),maintype="application",subtype="pdf",filename=f"TRIVENI-{item['case_id']}-v{brief['version']}.pdf")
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

class DeliveryReceipt(BaseModel):
    notification_id:int=Field(gt=0)
    case_id:str=Field(max_length=80)
    outcome:Literal["delivered","bounced"]

@router.post("/delivery-confirmation")
async def delivery_confirmation(body:DeliveryReceipt,request:Request,x_delivery_time:str=Header(default=""),x_delivery_signature:str=Header(default="")):
    secret=os.getenv("TRIVENI_DELIVERY_WEBHOOK_SECRET","")
    if len(secret)<32:raise HTTPException(503,"Delivery confirmations are unconfigured.")
    if not x_delivery_time.isascii() or not x_delivery_time.isdecimal() or len(x_delivery_time)>12 or abs(int(x_delivery_time)-time.time())>300:
        raise HTTPException(403,"Invalid delivery confirmation.")
    expected=hmac.new(secret.encode(),x_delivery_time.encode()+b"."+await request.body(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,x_delivery_signature.encode("ascii",errors="replace").decode()):
        raise HTTPException(403,"Invalid delivery confirmation.")
    state="provider_delivered" if body.outcome=="delivered" else "provider_bounced"
    with connection(True) as db:
        item=db.execute("SELECT * FROM notification_outbox WHERE id=? AND case_id=?",(body.notification_id,body.case_id)).fetchone()
        if not item:raise HTTPException(404,"Notification unavailable.")
        if item["state"]==state:return {"state":state}
        if item["state"]!="smtp_accepted":raise HTTPException(409,"A matching accepted message is required.")
        db.execute("UPDATE notification_outbox SET state=? WHERE id=?",(state,item["id"]))
        audit(db,item["case_id"],"notification_delivery","system",decision=state,evidence_refs=["notification:"+str(item["id"])])
        return {"state":state}

def reminders():
    from .governance import inbox
    with connection(True) as db:
        db.execute("DELETE FROM intake_previews WHERE expires<=?",(time.time(),))
        for r in inbox(db,"reviewer"):
            if r["first_review"] or not r["review_due"] or r["status"] in {"verified","rejected"}:continue
            remaining=r["review_due"]-time.time()
            if remaining>3600:continue
            event="overdue_review" if remaining<=0 else "sla_review_reminder"
            added=db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created) VALUES(?,?,?,?,?)",
                    (r["cases"][0],r["department"],event,event+"/"+r["incident_id"]+"/"+str(r["review_due"]),time.time()))
            if added.rowcount:
                for cid in r["cases"]:audit(db,cid,event,"system",decision=r["department"])

async def worker():
    next_check=0
    while True:
        try:
            if time.time()>=next_check:
                await asyncio.to_thread(reminders)
                next_check=time.time()+300
            from .twilio_wa import drain
            await drain()
            for _ in range(20):
                if not await asyncio.to_thread(deliver):break
        except Exception:
            # A transient storage outage leaves the lease retriable.
            pass
        await asyncio.sleep(15)

def can_read(db,actor,n):
    row=row_for(db,n["case_id"])
    if not actor.startswith("desk/"):return True
    from .coordination import area_ok
    return area_ok(actor,row) and (allowed(actor,row) or (n["event"]=="assistance_requested" and n["department"]==actor.split("/")[1] and db.execute("SELECT 1 FROM assistance WHERE incident_id=? AND department=? AND state IN ('requested','acknowledged')",(row["incident_id"],n["department"])).fetchone()))

@router.get("")
def list_notifications(authorization:str=Header(default=""),case_id:str|None=None):
    actor=staff(authorization)
    with connection() as db:
        result=[]
        query="SELECT id,case_id,department,event,created,state,ack FROM notification_outbox"
        for n in db.execute(query+(" WHERE case_id=?" if case_id else "")+" ORDER BY id DESC",(case_id,) if case_id else ()):
            if can_read(db,actor,n):result.append(dict(n))
            if not case_id and len(result)>=100:break
        return result

@router.post("/{nid}/ack")
def acknowledge(nid:int,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        n=db.execute("SELECT * FROM notification_outbox WHERE id=?",(nid,)).fetchone()
        if not n:raise HTTPException(404,"Notification unavailable.")
        if not can_read(db,actor,n):raise HTTPException(404,"Notification unavailable.")
        if n["ack"] is None:
            db.execute("UPDATE notification_outbox SET ack=? WHERE id=?",(time.time(),nid))
            audit(db,n["case_id"],"notification_acknowledged",actor,evidence_refs=["notification:"+str(nid)])
        return {"acknowledged":True}
