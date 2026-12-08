"""Case-specific consultation rooms and independently acknowledged assistance requests."""
import json
import os
import re
import secrets
import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
from .cases import allowed, audit, connection, desk_areas, digest, owner, row_for, scoped, staff
from .intelligence import desks, language, norm, safety
from .operations import DESKS, Form, event, raise_signal
from .observations import reports

router=APIRouter(prefix="/api")
AUTH=Header(default="")
TOKEN=Header(default="")
ROOM=Header(default="",alias="X-Room-Token")


def area_ok(actor,row):
    areas=desk_areas(actor)
    return areas is None or row["location_id"] in areas


def actor_for(db,row,header,token):
    if not header:
        owner(row,token)
        return "citizen"
    actor=staff(header)
    if allowed(actor,row):
        return actor
    if actor.startswith("desk/") and area_ok(actor,row) and db.execute(
        "SELECT 1 FROM assistance WHERE case_id=? AND incident_id=? AND department=? AND state='acknowledged'",
        (row["id"],row["incident_id"],actor.split("/")[1])).fetchone():
        return actor
    raise HTTPException(404,"Consultation unavailable.")


def record(db,row,actor,action,note,previous=None,decision=None):
    ref=event(db,row["id"],actor,action,note)
    audit(db,row["id"],action,actor,entity_type="incident",entity_id=row["incident_id"],previous=previous,
          decision=decision,reason_ref=f"event:{ref}",evidence_refs=[f"event:{ref}"])
    return ref


class Assistance(Form):
    required:bool=False
    department:str=Field(max_length=80)
    reason:str=Field(min_length=5,max_length=300)


@router.post("/officer/cases/{cid}/assistance")
def request_help(cid:str,body:Assistance,authorization:str=AUTH):
    actor=staff(authorization)
    with connection(True) as db:
        row=scoped(actor,row_for(db,cid))
        desk=DESKS.get(body.department)
        if not desk or not any(body.department in desks(c,row["location_id"]) for c in desk["issue_categories"]):
            raise HTTPException(422,"Choose an eligible supporting desk for this verified area.")
        existing=db.execute("SELECT * FROM assistance WHERE incident_id=? AND department=?",(row["incident_id"],body.department)).fetchone()
        if body.required:
            from .operations import work
            if work(db,row["incident_id"])["status"] in {"verified","rejected","awaiting_feedback"}:
                raise HTTPException(409,"Reopen the case before adding required work.")
        if existing and existing["state"]!="declined":
            if body.required and db.execute("INSERT OR IGNORE INTO required_assistance(request_id,due) VALUES(?,?)",(existing["id"],time.time()+desk["demo_first_review_hours"]*3600 if desk["demo_first_review_hours"] is not None else None)).rowcount:
                record(db,row,actor,"support_work_required",body.reason,decision=body.department)
            return {"id":existing["id"],"state":existing["state"]}
        rid=existing["id"] if existing else uuid4().hex
        now=time.time()
        db.execute("""INSERT INTO assistance VALUES(?,?,?,?,'requested',?,?,?) ON CONFLICT(incident_id,department)
                      DO UPDATE SET state='requested',reason=excluded.reason,updated=excluded.updated,case_id=excluded.case_id""",
                   (rid,row["incident_id"],cid,body.department,body.reason,now,now))
        if body.required:
            hours=desk["demo_first_review_hours"]
            db.execute("INSERT OR REPLACE INTO required_assistance(request_id,due) VALUES(?,?)",(rid,now+hours*3600 if hours is not None else None))
        record(db,row,actor,"assistance_requested",body.reason,decision={"department":body.department,"state":"requested"})
        return {"id":rid,"state":"requested"}


@router.get("/officer/assistance")
def assistance_queue(authorization:str=AUTH):
    actor=staff(authorization)
    with connection() as db:
        out=[]
        for help_row in db.execute("SELECT * FROM assistance ORDER BY updated DESC"):
            row=row_for(db,help_row["case_id"])
            if row["incident_id"]!=help_row["incident_id"]:
                continue
            mine=actor.startswith("desk/") and actor.split("/")[1]==help_row["department"] and area_ok(actor,row)
            if mine or allowed(actor,row):
                requirement=db.execute("SELECT due,state FROM required_assistance WHERE request_id=?",(help_row["id"],)).fetchone()
                out.append({**dict(help_row),"requirement":dict(requirement) if requirement else None,"can_respond":mine,"location_id":row["location_id"]})
        return out


class Reply(Form):
    state:Literal["acknowledged","declined"]
    reason:str=Field(min_length=4,max_length=300)


@router.post("/officer/assistance/{rid}")
def review_help(rid:str,body:Reply,authorization:str=AUTH):
    actor=staff(authorization)
    with connection(True) as db:
        item=db.execute("SELECT * FROM assistance WHERE id=?",(rid,)).fetchone()
        if not item:
            raise HTTPException(404,"Request unavailable.")
        row=row_for(db,item["case_id"])
        if (not actor.startswith("desk/") or actor.split("/")[1]!=item["department"] or not area_ok(actor,row)
                or row["incident_id"]!=item["incident_id"]):
            raise HTTPException(403,"The invited desk must review this request.")
        if item["state"]!="requested":
            raise HTTPException(409,"This request already has a decision.")
        db.execute("UPDATE assistance SET state=?,updated=? WHERE id=?",(body.state,time.time(),rid))
        record(db,row,actor,"assistance_"+body.state,body.reason,previous="requested",decision=body.state)
        return {"state":body.state}


def open_room(db,row):
    return db.execute("SELECT * FROM relay_rooms WHERE case_id=? AND incident_id=? AND ended IS NULL",
                      (row["id"],row["incident_id"])).fetchone()


def rtc_configured():
    return all(re.fullmatch(r"[a-fA-F0-9]{32}",os.getenv(k,"")) for k in ("AGORA_APP_ID","AGORA_APP_CERTIFICATE"))


@router.post("/cases/{cid}/relay/join")
def join(cid:str,authorization:str=AUTH,x_case_token:str=TOKEN):
    with connection(True) as db:
        row=row_for(db,cid)
        actor=actor_for(db,row,authorization,x_case_token)
        room=open_room(db,row)
        if not room:
            db.execute("UPDATE relay_rooms SET ended=? WHERE case_id=? AND ended IS NULL",(time.time(),cid))
            rid=uuid4().hex
            db.execute("INSERT INTO relay_rooms VALUES(?,?,?,?,NULL)",(rid,cid,row["incident_id"],time.time()))
            record(db,row,actor,"consultation_opened","Internal consultation opened.",decision=rid)
        else:
            rid=room["id"]
        uid=secrets.randbelow(2**31-1)+1
        key=secrets.token_urlsafe(32)
        expiry=int(time.time())+900
        db.execute("""INSERT INTO relay_members VALUES(?,?,?,?,?) ON CONFLICT(room,actor) DO UPDATE SET
                   uid=excluded.uid,token_hash=excluded.token_hash,expires=excluded.expires""",(rid,uid,actor,digest(key),expiry))
        record(db,row,actor,"consultation_joined","Joined the internal text consultation.",decision=rid)
        return {"room":rid,"uid":uid,"token":key,"expires":expiry,"rtc_configured":rtc_configured()}


def membership(db,cid,rid,header,token,key):
    row=row_for(db,cid)
    actor=actor_for(db,row,header,token)
    room=open_room(db,row)
    member=db.execute("SELECT uid FROM relay_members WHERE room=? AND actor=? AND token_hash=? AND expires>?",
                      (rid,actor,digest(key),time.time())).fetchone()
    if not room or room["id"]!=rid or not member:
        raise HTTPException(403,"Consultation ended or membership expired. Rejoin to continue.")
    return row,actor,member["uid"]


class RoomAction(Form):
    action:Literal["message","interpret","correct","handover","leave","end","media"]
    note:str=Field(default="",max_length=800)
    field:Literal["people_affected","reported_injury","location","incident_type"]|None=None
    source_event:int|None=Field(default=None,ge=0)
    target_language:Literal["hi","en","bho","awa","hinglish"]|None=None


class DraftRequest(Form):
    source_event:int=Field(ge=0)
    target_language:Literal["hi","en","bho","awa","hinglish"]


def observation(db,row,source):
    if source==0:
        return row["text"]
    msg=db.execute("SELECT note FROM case_events WHERE case_id=? AND id=? AND kind IN ('message','staff_message','consultation_message','consultation_handover')",
                   (row["id"],source)).fetchone()
    return msg[0] if msg else None


@router.post("/cases/{cid}/relay/{rid}/draft")
async def translate(cid:str,rid:str,body:DraftRequest,authorization:str=AUTH,x_case_token:str=TOKEN,x_room_token:str=ROOM):
    from .interpretation import draft
    with connection() as db:
        row,actor,_=membership(db,cid,rid,authorization,x_case_token,x_room_token)
        if actor=="citizen":
            raise HTTPException(403,"Consultation staff review required.")
        source=observation(db,row,body.source_event)
        if not source:
            raise HTTPException(422,"Choose an observation from this case.")
    start=time.monotonic()
    ref=f"event:{body.source_event}" if body.source_event else "report:"+cid
    try:
        result=await draft(source,body.target_language)
    except HTTPException:
        with connection(True) as db:
            audit(db,cid,"translation_unavailable",actor,evidence_refs=[ref],latency_ms=round((time.monotonic()-start)*1000))
        raise
    with connection(True) as db:
        membership(db,cid,rid,authorization,x_case_token,x_room_token)
        audit(db,cid,"translation_drafted",actor,evidence_refs=[ref],model_version=result["model"],decision="awaiting_staff_review",
              latency_ms=round((time.monotonic()-start)*1000),estimated_cost_usd=result["estimated_cost_usd"])
    return result


@router.post("/cases/{cid}/relay/{rid}")
def room_action(cid:str,rid:str,body:RoomAction,authorization:str=AUTH,x_case_token:str=TOKEN,x_room_token:str=ROOM):
    with connection(True) as db:
        row,actor,uid=membership(db,cid,rid,authorization,x_case_token,x_room_token)
        if body.action=="media":
            if not rtc_configured():
                raise HTTPException(503,"Live media is unavailable. Text consultation remains available.")
            from agora_token_builder import RtcTokenBuilder
            expiry=int(time.time())+120
            app=os.environ["AGORA_APP_ID"]
            token=RtcTokenBuilder.buildTokenWithUid(app,os.environ["AGORA_APP_CERTIFICATE"],rid,uid,1,expiry)
            record(db,row,actor,"media_consent","Participant requested a short-lived media connection.",decision=rid)
            return {"app":app,"channel":rid,"uid":uid,"token":token,"expires":expiry}
        if body.action in {"correct","handover","interpret"} and actor=="citizen":
            raise HTTPException(403,"Authorized consultation staff required.")
        if body.action in {"message","interpret","correct","handover"} and not body.note:
            raise HTTPException(422,"Enter a message or review note.")
        if body.action=="correct":
            if not body.field or body.source_event is None:
                raise HTTPException(422,"Select a field and its source message.")
            source=observation(db,row,body.source_event)
            if not source:
                raise HTTPException(422,"Choose evidence from this case.")
            db.execute("INSERT INTO relay_facts(room,at,actor,field,value,reason) VALUES(?,?,?,?,?,?)",
                       (rid,time.time(),actor,body.field,body.note,f"event:{body.source_event}" if body.source_event else "report:"+cid))
        elif body.action=="interpret":
            source=observation(db,row,body.source_event)
            if not source or not body.target_language:
                raise HTTPException(422,"Select the original message and translation language.")
            eid=event(db,cid,actor,"staff_interpretation",source,body.note,body.target_language)
            audit(db,cid,"interpretation_added",actor,evidence_refs=[f"event:{body.source_event}" if body.source_event else "report:"+cid,f"event:{eid}"],decision=rid)
            raise_signal(db,row,body.note,actor)
            return {"saved":True}
        elif body.action=="end":
            db.execute("UPDATE relay_rooms SET ended=? WHERE id=?",(time.time(),rid))
            db.execute("DELETE FROM relay_members WHERE room=?",(rid,))
        elif body.action=="leave":
            db.execute("DELETE FROM relay_members WHERE room=? AND actor=?",(rid,actor))
        record(db,row,actor,"consultation_"+body.action,body.note or body.action,decision=rid)
        if body.action in {"message","correct"}:
            raise_signal(db,row,body.note,actor)
        return {"saved":True}


@router.get("/cases/{cid}/relay/{rid}")
def brief(cid:str,rid:str,authorization:str=AUTH,x_case_token:str=TOKEN,x_room_token:str=ROOM):
    with connection() as db:
        row,_,_=membership(db,cid,rid,authorization,x_case_token,x_room_token)
        msgs=[dict(id=0,at=row["received"],actor="citizen",kind="report",note=row["text"],translation=None)]
        msgs.extend(dict(m) for m in db.execute("""SELECT id,at,actor,kind,note,translation FROM case_events
           WHERE case_id=? AND kind IN ('consultation_message','consultation_handover','message','staff_message','staff_interpretation')
           ORDER BY id""",(cid,)))
        signals=[]
        for m in msgs:
            content=m["translation"] or m["note"]
            found,_=safety(content)
            for tag,_,quote in found:
                signals.append({"indicator":tag,"quote":quote,"source_id":m["id"],"at":m["at"]})
            m["language"]=language(norm(m["note"]))
            m["reported_observations"]=reports(m["note"])
        facts=[dict(f) for f in db.execute("SELECT at,actor,field,value,reason FROM relay_facts WHERE room=? ORDER BY id",(rid,))]
        d=json.loads(row["current"] or "{}")
        participants=[r[0] for r in db.execute("SELECT actor FROM relay_members WHERE room=? AND expires>?",(rid,time.time()))]
        return {"incident_id":row["incident_id"],"location":row["location_label"] or row["location_id"],"urgency":d.get("urgency"),
                "summary":d.get("summary"),"summary_source":"rules" if json.loads(row["run_info"] or "{}").get("fallback") else "assessment",
                "signals":signals,"messages":msgs,"facts":facts,"participants":participants,"missing":d.get("missing_information",[])}

class FinishSupport(Form):
    exception:bool=False
    reason:str=Field(min_length=6,max_length=300)

@router.post("/officer/assistance/{rid}/finish")
def finish_support(rid:str,body:FinishSupport,authorization:str=AUTH):
    actor=staff(authorization,reviewer=body.exception)
    with connection(True) as db:
        item=db.execute("SELECT * FROM assistance WHERE id=?",(rid,)).fetchone()
        if not item:raise HTTPException(404,"Unknown work item.")
        row=row_for(db,item["case_id"])
        if row["incident_id"]!=item["incident_id"]:raise HTTPException(409,"The incident relationship has changed.")
        if body.exception:scoped(actor,row)
        elif not (area_ok(actor,row) and actor.startswith("desk/") and actor.split("/")[1]==item["department"] and item["state"]=="acknowledged"):
            raise HTTPException(403,"An acknowledged supporting desk must record its own completion.")
        state="waived" if body.exception else "completed"
        if not db.execute("UPDATE required_assistance SET state=? WHERE request_id=? AND state='open'",(state,rid)).rowcount:
            raise HTTPException(409,"Required work is already closed or unavailable.")
        record(db,row,actor,"support_work_closed",body.reason,decision={"department":item["department"],"state":state})
        return {"state":state}
