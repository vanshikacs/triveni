"""Role-scoped read cursors over existing durable audit events and desk jobs."""
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from .cases import connection, owner, row_for, staff, audit
from .notifications import can_read
router=APIRouter(prefix="/api")
CITIZEN_EVENTS={"complaint_verified","complaint_rejected","issue_escalated","emergency_escalated","received","department_recommended","department_transferred","assignment_accepted","officer_assigned",
                "clarification_requested","status_updated","department_update","staff_message","resolution_submitted",
                "complaint_reopened","recognition_approved","contribution_credited","overdue_review","citizen_feedback_received"}
CITIZEN_EVENTS.update({"sla_review_reminder","sla_repair_reminder","overdue_repair","feedback_requested"})

class Mark(BaseModel):
    through:int=Field(ge=0)

def cursor(db,actor,cid):
    row=db.execute("SELECT last_seq FROM notice_cursors WHERE actor=? AND case_id=?",(actor,cid)).fetchone()
    return row[0] if row else 0

def advance(db,actor,cid,seq):
    db.execute("INSERT INTO notice_cursors VALUES(?,?,?) ON CONFLICT(actor,case_id) DO UPDATE SET last_seq=max(last_seq,excluded.last_seq)",(actor,cid,seq))

@router.get("/cases/{cid}/notices")
def citizen_notices(cid:str,x_case_token:str=Header(default="")):
    with connection() as db:
        owner(row_for(db,cid),x_case_token)
        last=cursor(db,"owner",cid)
        args=tuple(sorted(CITIZEN_EVENTS));marks=",".join("?" for _ in args)
        base=" FROM triage_log WHERE case_id=? AND action IN ("+marks+")"
        rows=[dict(r) for r in db.execute("SELECT seq AS id,case_id,action AS event,at AS created"+base+" ORDER BY seq DESC LIMIT 40",(cid,*args))]
        unread=db.execute("SELECT count(*)"+base+" AND seq>?",(cid,*args,last)).fetchone()[0]
        return {"items":[dict(r,read=r["id"]<=last) for r in rows],"unread":unread}

@router.post("/cases/{cid}/notices/read")
def read_citizen(cid:str,body:Mark,x_case_token:str=Header(default="")):
    with connection(True) as db:
        owner(row_for(db,cid),x_case_token)
        maximum=db.execute("SELECT coalesce(max(seq),0) FROM triage_log WHERE case_id=?",(cid,)).fetchone()[0]
        advance(db,"owner",cid,min(maximum,body.through))
    return {"read":True}

@router.get("/officer/notice-feed")
def desk_notices(authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        last=cursor(db,actor,"desk");items=[];unread=0
        for row in db.execute("""SELECT n.id,n.case_id,n.department,n.event,n.created,n.state,n.ack,
                json_extract(c.current,'$.category') category, json_extract(c.current,'$.urgency') urgency,c.stage
                FROM notification_outbox n JOIN triage_cases c ON c.id=n.case_id ORDER BY n.id DESC"""):
            if not can_read(db,actor,row):continue
            unread+=int(row["id"]>last)
            if len(items)<100:items.append(dict(row,read=row["id"]<=last))
        return {"items":items,"unread":unread}

@router.post("/officer/notice-feed/read")
def read_desk(body:Mark,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        row=db.execute("SELECT * FROM notification_outbox WHERE id=?",(body.through,)).fetchone()
        if not row or not can_read(db,actor,row):raise HTTPException(404,"Notification unavailable.")
        advance(db,actor,"desk",body.through)
    return {"read":True}

@router.post("/officer/notifications/{nid}/retry")
def retry(nid:int,authorization:str=Header(default="")):
    actor=staff(authorization)
    from .cases import profile
    if profile(actor)=="auditor":raise HTTPException(403,"Delivery retries require operational staff access.")
    with connection(True) as db:
        row=db.execute("SELECT * FROM notification_outbox WHERE id=?",(nid,)).fetchone()
        if not row or not can_read(db,actor,row):raise HTTPException(404,"Notification unavailable.")
        if row["state"] not in {"failed","provider_bounced","awaiting_email_configuration"}:raise HTTPException(409,"Retry a failed delivery or configure email for an in-app notice first.")
        db.execute("UPDATE notification_outbox SET state='retry',attempts=0,next_at=0 WHERE id=?",(nid,))
        audit(db,row["case_id"],"notification_retried",actor,evidence_refs=["notification:"+str(nid)])
    return {"state":"retry"}

