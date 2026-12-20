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
    local_event=action in {"received","community_contribution_created","community_contribution_updated"}
    from .twilio_wa import queue_update
    queue_update(db,cid,action,key,fields)
    milestones={"department_recommended","department_transferred","officer_assigned","assignment_accepted","emergency_escalated",
                "issue_escalated","status_updated","resolution_submitted","complaint_reopened","assistance_requested",
                "child_ticket_created","support_work_closed","support_work_required","citizen_feedback_received"}
    rerouted=action=="officer_decision" and (fields.get("previous") or {}).get("department")!=(fields.get("decision") or {}).get("department")
    if not local_event and not rerouted and action not in EVENTS|milestones|{"evidence_added","verification_review"}:return
    row=row_for(db,cid)
    target=json.loads(row["current"] or "{}").get("suggested_department")
    if isinstance(fields.get("decision"),dict):target=fields["decision"].get("department") or target
    if action in {"child_ticket_created","support_work_required"} and isinstance(fields.get("decision"),str):target=fields["decision"]
    email=bool(target and (rerouted or action in milestones))
    db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created,state) VALUES(?,?,?,?,?,?)",
               (cid,target,action,key,time.time(),"pending" if email else "in_app_only"))
    if email:
        from .briefs import capture
        brief=capture(db,cid)
        if brief:db.execute("INSERT OR IGNORE INTO notice_briefs SELECT id,? FROM notification_outbox WHERE dedup=?",(brief["id"],key))

def deliver():
    now=time.time()
    with connection(True) as db:
        db.execute("UPDATE notification_outbox SET state='delivery_unknown',lease=NULL WHERE state='sending' AND next_at<=?",(now,))
        item=db.execute("""SELECT * FROM notification_outbox WHERE state IN ('pending','retry')
                  AND next_at<=? ORDER BY id LIMIT 1""",(now,)).fetchone()
        if not item:return False
        supporting_desk=None
        if item["department"] and item["event"]!="department_summary":
            row=row_for(db,item["case_id"])
            primary=json.loads(row["current"] or "{}").get("suggested_department")
            supporting=db.execute("SELECT 1 FROM assistance WHERE incident_id=? AND department=? AND state IN ('requested','acknowledged')",(row["incident_id"],item["department"])).fetchone()
            if item["department"]!=primary and supporting:supporting_desk=item["department"]
            if item["department"]!=primary and not supporting:
                db.execute("UPDATE notification_outbox SET state='superseded',lease=NULL WHERE id=?",(item["id"],))
                audit(db,item["case_id"],"notification_delivery","system",decision="superseded",evidence_refs=["notification:"+str(item["id"])])
                return True
        lease=uuid4().hex
        db.execute("UPDATE notification_outbox SET state='sending',attempts=attempts+1,next_at=?,lease=? WHERE id=?",
                   (now+90,lease,item["id"]))
    state="awaiting_email_configuration"
    submitted=False
    try:
        with connection() as db:
            brief=db.execute("SELECT b.* FROM incident_briefs b JOIN notice_briefs n ON n.brief_id=b.id WHERE n.notice_id=?",(item["id"],)).fetchone()
            summary=db.execute("SELECT snapshot FROM summary_notices WHERE notice_id=?",(item["id"],)).fetchone()
        if os.getenv("TRIVENI_SMTP_HOST"):
            approved=json.loads(os.getenv("TRIVENI_APPROVED_DESK_EMAILS") or "{}")
            desk_recipient=approved.get(item["department"]) if os.getenv("TRIVENI_GOV_EMAIL_AUTHORIZED")=="1" and os.getenv("TRIVENI_DEMO_MODE")!="1" else None
            recipient=desk_recipient or os.getenv("TRIVENI_SMTP_SANDBOX_TO")
            if not recipient:raise ValueError("No approved recipient")
            msg=EmailMessage()
            msg["Subject"]="TRIVENI · department workspace update"
            msg["To"]=recipient
            msg["From"]=os.environ["TRIVENI_SMTP_FROM"]
            msg["Message-ID"]="<"+item["case_id"]+"."+str(item["id"])+"@triveni.invalid>"
            origin=(os.getenv("TRIVENI_PUBLIC_ORIGIN") or os.getenv("PUBLIC_BASE_URL") or "").rstrip("/")
            if not origin.startswith("https://"):raise ValueError("Configure the public HTTPS origin")
            msg.set_content("Department performance summary\nWorkspace: "+origin+"/#reports" if summary else
                            "Event: "+item["event"]+"\nCase: "+item["case_id"]+"\nWorkspace: "+origin+("/#desk" if supporting_desk else "/#desk/"+item["case_id"]))
            if summary:
                from .briefs import document
                content=document("Department Performance Summary",json.loads(summary[0]).items(),item["created"],1,"Department workspace")
                msg.add_attachment(content,maintype="application",subtype="pdf",filename="TRIVENI-department-summary.pdf")
            if brief:
                from .briefs import render
                attachment=render(brief,minimized=not desk_recipient,supporting_desk=supporting_desk,department_email=True)
                msg.add_attachment(attachment,maintype="application",subtype="pdf",filename=f"TRIVENI-{item['case_id']}-v{brief['version']}.pdf")
            with smtplib.SMTP(os.environ["TRIVENI_SMTP_HOST"],int(os.getenv("TRIVENI_SMTP_PORT","587")),timeout=8) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                if os.getenv("TRIVENI_SMTP_USER"):smtp.login(os.environ["TRIVENI_SMTP_USER"],os.environ["TRIVENI_SMTP_PASSWORD"])
                submitted=True
                smtp.send_message(msg)
            state="smtp_accepted"
    except smtplib.SMTPResponseException as error:
        state="failed" if error.smtp_code>=500 or item["attempts"]>=4 else "retry"
    except (OSError,smtplib.SMTPException,ValueError,KeyError):
        state="delivery_unknown" if submitted else "failed" if item["attempts"]>=4 else "retry"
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
        if item["state"] not in {"smtp_accepted","delivery_unknown"}:raise HTTPException(409,"A matching accepted message is required.")
        db.execute("UPDATE notification_outbox SET state=? WHERE id=?",(state,item["id"]))
        audit(db,item["case_id"],"notification_delivery","system",decision=state,evidence_refs=["notification:"+str(item["id"])])
        return {"state":state}

def reminders():
    from .governance import inbox
    with connection(True) as db:
        now=time.time()
        db.execute("DELETE FROM intake_previews WHERE expires<=?",(now,))
        db.execute("DELETE FROM citizen_sessions WHERE expires<=?",(now,))
        db.execute("DELETE FROM staff_sessions WHERE expires<=?",(now,))
        db.execute("DELETE FROM wa_pairing WHERE expires<=?",(now,))
        rows=inbox(db,"reviewer")
        hours=max(1,int(os.getenv("TRIVENI_REMINDER_HOURS") or "24"))
        days=int(os.getenv("TRIVENI_DEPARTMENT_SUMMARY_DAYS") or "0")
        if 1<=days<=366:
            from .briefs import department_summary, DESKS
            end=int(now//(days*86400))*days*86400
            start=end-days*86400
            cohort=[r for r in rows if start<=r["received"]<end and r["department"] in DESKS]
            for desk in {r["department"] for r in cohort}:
                anchor=next(r["cases"][0] for r in cohort if r["department"]==desk)
                added=db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created) VALUES(?,?,'department_summary',?,?)",
                                 (anchor,desk,f"department-summary/{desk}/{start}/{end}",now))
                if added.rowcount:db.execute("INSERT INTO summary_notices VALUES(?,?)",(added.lastrowid,json.dumps(department_summary(db,cohort,desk,start,end),ensure_ascii=False)))
        for r in rows:
            if r["status"] in {"verified","rejected","awaiting_feedback"}:continue
            repair = bool(r["first_review"])
            if repair:
                if r["priority"] not in {"P2","P3","P4"} or not r["department"]:continue
                target_hours=int(os.getenv("TRIVENI_DEMO_REPAIR_HOURS") or 72)
                if target_hours<=0:continue
                due=r["received"]+target_hours*3600
            else:
                due=r["review_due"]
            if due is None:continue
            remaining=due-now
            if remaining>3600:continue
            if repair:
                event="overdue_repair" if remaining<=0 else "sla_repair_reminder"
            else:
                event="overdue_review" if remaining<=0 else "sla_review_reminder"
            key=f"{event}/{r['incident_id']}/{due}/{int(max(0,-remaining)//(hours*3600))}"
            added=db.execute("INSERT OR IGNORE INTO notification_outbox(case_id,department,event,dedup,created) VALUES(?,?,?,?,?)",
                    (r["cases"][0],r["department"],event,key,now))
            if added.rowcount:
                from .operations import event as timeline_event
                from .wa_lifecycle import MESSAGES
                for cid in r["cases"]:
                    ref=timeline_event(db,cid,"system",event,MESSAGES[event][0])
                    audit(db,cid,event,"system",decision={"department":r["department"],"demo_due":due},evidence_refs=[f"event:{ref}"])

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
