"""Incident updates and receipt-private conversations use the canonical case event stream."""
import base64
import hashlib
import time
from uuid import UUID, uuid4
from fastapi.responses import Response
from typing import Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
from .cases import allowed, connection, row_for, audit, profile
from .operations import clean_photo, Form, authorize, event, raise_signal

router=APIRouter(prefix="/api")
Channel=Literal["official","community","private"]
def participant(db,row,header,token):
    from .coordination import actor_for
    return actor_for(db,row,header,token)

PRIVATE={"message","staff_message","clarification_requested","staff_interpretation"}
OFFICIAL={"response_status","assignment_accepted","officer_assigned","department_transferred","resolution_submitted","status_updated","complaint_reopened","complaint_verified","incident_verified","incident_reopened"}

class Attachment(Form):
    mime:Literal["image/jpeg","image/png","audio/webm","audio/mp4","audio/ogg","audio/wav"]
    content:str=Field(min_length=8,max_length=2796204)

class Post(Form):
    request_id:UUID|None=None
    attachment:Attachment|None=None
    channel:Channel
    note:str=Field(min_length=2,max_length=800)

class Read(Form):
    channel:Channel
    through:int=Field(ge=0)

class Moderation(Form):
    decision:Literal["published","withheld"]
    public_text:str=Field(default="",max_length=800)

def thread(db,row,actor):
    cid,iid=row["id"],row["incident_id"]
    cursors=dict(db.execute("SELECT channel,through_event FROM communication_reads WHERE case_id=? AND reader=?",(cid,actor)))
    messages={k:[] for k in ("official","community","private")}
    for e in db.execute("""SELECT e.*,p.channel,p.state,p.published_text,p.author_desk,m.mime FROM case_events e LEFT JOIN communication_media m ON m.event_id=e.id
       LEFT JOIN communication_posts p ON p.event_id=e.id
       WHERE e.case_id=? OR (p.incident_id=? AND p.channel IN ('community','official') AND p.state='published'
       AND EXISTS(SELECT 1 FROM triage_cases c WHERE c.id=e.case_id AND c.incident_id=?))
       ORDER BY e.id""",(cid,iid,iid)):
        kind=e["channel"] or ("private" if e["kind"] in PRIVATE else "official" if e["kind"] in OFFICIAL else None)
        if e["state"]=="superseded" or not kind or (actor!="citizen" and not allowed(actor,row) and kind!="official"):continue
        own=e["case_id"]==cid
        state=e["state"] or "recorded"
        note=e["published_text"] if state=="published" and kind=="community" else e["note"]
        source=e["author_desk"] or (e["actor"].split("/")[1] if e["actor"].startswith("desk/") else e["actor"].split("/")[0])
        messages[kind].append(dict(id=e["id"],at=e["at"],source=source,kind=e["kind"],state=state,note=note,
           role="Citizen" if e["actor"]=="citizen" else "System" if e["actor"] in ("system","ai") else "Authorized staff",
           department=source if source.startswith("TRV-") else None,media=e["mime"],mine=own and e["actor"]==actor,can_moderate=own and state=="pending" and actor!="citizen" and profile(actor) in {"state_administrator","department_supervisor"}))
    return {"channels":messages,"unread":{k:sum(m["id"]>cursors.get(k,0) and not m["mine"] for m in v) for k,v in messages.items()}}

@router.get("/cases/{cid}/communications")
def messages(cid:str,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection() as db:
        row=row_for(db,cid)
        return thread(db,row,participant(db,row,authorization,x_case_token))

@router.post("/cases/{cid}/communications")
def write(cid:str,body:Post,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection(True) as db:
        row=row_for(db,cid);actor=participant(db,row,authorization,x_case_token)
        if actor!="citizen" and not allowed(actor,row) and body.channel!="official":raise HTTPException(403,"Supporting desks may post official updates only.")
        if (body.channel=="official" and actor=="citizen") or (body.channel=="community" and actor!="citizen"):
            raise HTTPException(403,"This account cannot post to this channel.")
        state={"official":"published","community":"pending","private":"recorded"}[body.channel]
        kind={"official":"department_update","community":"community_observation","private":"message" if actor=="citizen" else "staff_message"}[body.channel]
        fingerprint=hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        if body.request_id:
            old=db.execute("SELECT fingerprint,event_id FROM message_receipts WHERE case_id=? AND actor=? AND request_id=?",
                           (cid,actor,str(body.request_id))).fetchone()
            if old:
                if old[0]!=fingerprint:raise HTTPException(409,"This send receipt belongs to a different message.")
                return {"id":old[1],"state":state}
        media=body.attachment
        if media:
            if body.channel!="private":raise HTTPException(422,"Attachments are available in private complaint conversations.")
            if db.execute("SELECT count(*) FROM communication_media m JOIN case_events e ON e.id=m.event_id WHERE e.case_id=?",(cid,)).fetchone()[0]>=24:
                raise HTTPException(409,"This complaint has reached its message attachment limit.")
            mime=media.mime
            if mime.startswith("image/"):
                data=clean_photo(media.content);mime="image/jpeg"
            else:
                try:data=base64.b64decode(media.content,validate=True)
                except ValueError:raise HTTPException(422,"Invalid recording.")
                from .intake_source import valid_audio
                if not valid_audio(data,mime) or len(data)>2*1024*1024:raise HTTPException(422,"Unsupported audio or recording too large.")
        ref=event(db,cid,actor,kind,body.note)
        if media:db.execute("INSERT INTO communication_media VALUES(?,?,?)",(ref,mime,data))
        if body.request_id:db.execute("INSERT INTO message_receipts VALUES(?,?,?,?,?)",(cid,actor,str(body.request_id),fingerprint,ref))
        desk=(actor.split("/")[1] if actor.startswith("desk/") else actor)
        db.execute("INSERT INTO communication_posts VALUES(?,?,?,?,?,?,NULL)",(ref,row["incident_id"],body.channel,state,None,desk))
        audit(db,cid,kind,actor,decision={"channel":body.channel,"state":state},evidence_refs=[f"event:{ref}"])
        if actor=="citizen" and body.channel=="private":
            last=db.execute("""SELECT kind FROM case_events WHERE case_id=? AND id<? AND
                kind IN ('clarification_requested','message') ORDER BY id DESC LIMIT 1""",(cid,ref)).fetchone()
            if last and last[0]=="clarification_requested":
                audit(db,cid,"clarification_received",actor,evidence_refs=[f"event:{ref}"])
        if body.channel=="official":
            for member in db.execute("SELECT id FROM triage_cases WHERE incident_id=? AND id!=?",(row["incident_id"],cid)):
                # The thread already shares the original post. Each receipt needs its own notice and timeline entry.
                event(db,member["id"],actor,kind,body.note)
                audit(db,member["id"],kind,actor,decision={"channel":"official","state":"published"},evidence_refs=[f"event:{ref}"])
        if actor=="citizen":raise_signal(db,row,body.note,actor)
        return {"id":ref,"state":state}

@router.post("/cases/{cid}/communications/read")
def read(cid:str,body:Read,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection(True) as db:
        row=row_for(db,cid);actor=participant(db,row,authorization,x_case_token)
        items=thread(db,row,actor)["channels"][body.channel]
        last=max((m["id"] for m in items if m["id"]<=body.through),default=0)
        db.execute("""INSERT INTO communication_reads VALUES(?,?,?,?) ON CONFLICT(case_id,reader,channel)
             DO UPDATE SET through_event=max(through_event,excluded.through_event)""",(cid,actor,body.channel,last))
        return {"through":last}

@router.post("/officer/cases/{cid}/community/{eid}")
def moderate(cid:str,eid:int,body:Moderation,authorization:str=Header(default="")):
    with connection(True) as db:
        row=row_for(db,cid);actor=authorize(row,authorization,"")
        if actor=="citizen" or profile(actor) not in {"department_supervisor","state_administrator"}:
            raise HTTPException(403,"A supervisor must review community observations.")
        if body.decision=="published" and len(body.public_text)<2:raise HTTPException(422,"Enter the reviewed, privacy-safe text.")
        changed=db.execute("""UPDATE communication_posts SET state=?,published_text=?,reviewed_by=? WHERE event_id=?
            AND incident_id=? AND state='pending' AND event_id IN (SELECT id FROM case_events WHERE case_id=?)""",
            ("superseded" if body.decision=="published" else body.decision,None,actor,eid,row["incident_id"],cid)).rowcount
        if not changed:raise HTTPException(409,"Observation unavailable or already reviewed.")
        if body.decision=="published":
            published=event(db,cid,"citizen","reviewed_community_observation",body.public_text)
            db.execute("INSERT INTO communication_posts VALUES(?,?, 'community','published',?,'citizen',?)",(published,row["incident_id"],body.public_text,actor))
        audit(db,cid,"community_moderated",actor,decision=body.decision,evidence_refs=[f"event:{eid}"])
        return {"state":body.decision}

@router.get("/cases/{cid}/communications/{eid}/media")
def message_media(cid:str,eid:int,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection() as db:
        row=row_for(db,cid);actor=participant(db,row,authorization,x_case_token)
        if actor!="citizen" and not allowed(actor,row):raise HTTPException(403,"Private complaint access required.")
        item=db.execute("""SELECT m.* FROM communication_media m JOIN case_events e ON e.id=m.event_id
            JOIN communication_posts p ON p.event_id=e.id WHERE e.case_id=? AND e.id=? AND p.channel='private'""",(cid,eid)).fetchone()
        if not item:raise HTTPException(404,"Attachment unavailable.")
        return Response(item["content"],media_type=item["mime"],headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})

class TechnicalProblem(Form):
    component:Literal["Reporting","Tracking","Map","Messages","Account","Accessibility","Other"]
    description:str=Field(min_length=10,max_length=600)

@router.post("/support/technical")
def report_problem(body:TechnicalProblem):
    ref="TECH-"+uuid4().hex
    with connection(True) as db:
        db.execute("INSERT INTO technical_reports VALUES(?,?,?,?)",(ref,time.time(),body.component,body.description))
    return {"id":ref}

@router.get("/officer/technical-reports")
def technical_reports(authorization:str=Header(default="")):
    from .cases import staff
    staff(authorization,reviewer=True)
    with connection() as db:
        return [dict(r) for r in db.execute("SELECT * FROM technical_reports ORDER BY created DESC LIMIT 100")]
