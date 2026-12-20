"""Reviewed incident work and individual citizen histories in the intake database."""
import base64
import binascii
import io
import json
import time
from typing import Literal
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field

from .cases import audit, connection, dump, link_candidates, owner, present, profile, row_for, scoped, staff
from .intelligence import Category, DANGER, desks, directory, language, norm, safety

router = APIRouter(prefix="/api")
ACTIVE = {"acknowledged","assigned", "in_progress", "escalated", "reopened"}
DESKS = {d["id"]: d for d in directory()["departments"]}


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Evidence(Form):
    upload_id: UUID | None = None
    caption: str = Field(min_length=4, max_length=500)
    image: str | None = Field(default=None, max_length=2_800_000)


class Action(Form):
    action: Literal["accept","assign","progress","transfer","clarify","resolve","escalate","approve_brief","message","reopen","reject","verify"]
    revision: int = Field(ge=0)
    note: str = Field(min_length=3, max_length=800)
    assignee: str | None = Field(default=None,min_length=2,max_length=60)
    category: Category | None = None
    department: str | None = Field(default=None,max_length=80)
    evidence_id: str | None = Field(default=None,max_length=80)
    translated: str | None = Field(default=None,max_length=800)
    target_language: Literal["hi","en","awa","bho","hinglish"] | None = None


class Feedback(Form):
    cycle: int = Field(ge=1)
    outcome: Literal["confirmed","disputed"]
    rating: int = Field(ge=1,le=5)
    note: str = Field(default="",max_length=600)


class Message(Form):
    note: str = Field(min_length=1,max_length=800)


class Consent(Form):
    public: bool


class Recognition(Form):
    evidence_id: str = Field(max_length=80)
    reason: str = Field(min_length=5,max_length=240)


def event(db,cid,actor,kind,note,translated=None,target=None):
    return db.execute("""INSERT INTO case_events(case_id,at,actor,kind,note,original_language,translation,translation_language)
        VALUES(?,?,?,?,?,?,?,?)""",(cid,time.time(),actor,kind,note,language(norm(note)),translated,target)).lastrowid


def work(db,iid,by_id=None):
    row = by_id.get(iid) if by_id is not None else db.execute("SELECT * FROM incident_work WHERE incident_id=?",(iid,)).fetchone()
    return dict(row) if row else dict(incident_id=iid,status="new",assignee=None,first_review=None,cycle=0,revision=0)


def members(db,iid):
    return db.execute("SELECT * FROM triage_cases WHERE incident_id=? ORDER BY received",(iid,)).fetchall()


def authorize(row, authorization, token):
    if authorization:
        actor = staff(authorization)
        scoped(actor,row)
        return actor
    owner(row,token)
    return "citizen"


def evidence_rows(db,row):
    # Citizen uploads stay private. Only explicitly attached completion evidence is shared.
    return db.execute("""SELECT id,at,actor,caption,jpeg IS NOT NULL AS photo,cycle FROM case_evidence
       WHERE case_id=? OR id IN (SELECT evidence_id FROM case_shared_evidence WHERE case_id=?) ORDER BY at""",
       (row["id"],row["id"])).fetchall()


def ticket_detail(db,row,*,staff_view=False):
    cid,iid = row["id"],row["incident_id"]
    record = present(row)
    record["updated_at"]=db.execute("SELECT max(at) FROM triage_log WHERE case_id=?",(cid,)).fetchone()[0] or row["received"]
    record["emergency_desks"]=sorted({desk for tag in record["safety"] if tag in DANGER
                                      for desk in desks(DANGER[tag][0],row["location_id"])})
    if staff_view and row["original"]:
        record["original"]=json.loads(row["original"])
    events = [dict(e) for e in db.execute("""SELECT id,at,actor,kind,note,original_language,translation,translation_language
                      FROM case_events WHERE case_id=? ORDER BY id""",(cid,))]
    rec = db.execute("SELECT points,public,approved FROM eligible_case_recognition WHERE case_id=?",(cid,)).fetchone()
    assignment=work(db,iid)
    votes=[dict(r) for r in db.execute("""SELECT incident_id,cycle,at,outcome,rating,note FROM case_feedback
                          WHERE case_id=? ORDER BY at""",(cid,))]
    latest=next((v for v in votes if v["incident_id"]==iid and v["cycle"]==assignment["cycle"]),None)
    individual=latest["outcome"] if latest and assignment["status"] in {"awaiting_feedback","verified"} else assignment["status"]
    from .observations import reports,affected_count
    from .oversight import reviews
    verification=reviews(db,cid)
    linked=db.execute("SELECT count(DISTINCT owner_hash) FROM triage_cases WHERE incident_id=? AND id NOT IN (SELECT child FROM withdrawn_tickets)",(iid,)).fetchone()[0]
    ev=list(evidence_rows(db,row))
    coverage={"original_report":bool(row["text"]),"reported_location":bool(row["location_label"] or row["location_id"]),
              "supporting_attachment":bool(ev),"department_identified":bool((record["current"] or {}).get("suggested_department"))}
    credibility={"verification":verification[-1]["state"] if verification else "unverified",
                 "coverage":coverage,"independent_receipts":linked,"similar_candidates":len(json.loads(row["candidates"] or "[]")),
                 "reported_people":affected_count(row["text"]),"observations":reports(row["text"]),
                 "classification_confidence":None,"safety_reasons":record["safety"]}
    credits=[dict(r) for r in db.execute("SELECT kind,points,at FROM case_credits WHERE case_id=? ORDER BY at",(cid,))] if assignment["status"]=="verified" else []
    identity=db.execute("""SELECT i.reference FROM citizen_identity i JOIN citizen_wallet w USING(alias)
                           WHERE w.case_id=coalesce((SELECT parent FROM child_tickets WHERE child=?),?)""",(cid,cid)).fetchone() if staff_view else None
    return dict(case=record,reporter_reference=identity[0] if identity else None,credits=credits,credibility=credibility,case_status=individual,original_text=row["text"],location=row["location_label"],work=assignment,
                timeline=events,evidence=[dict(e) for e in ev],
                feedback=votes,recognition=dict(rec) if rec else None)


@router.get("/cases/{cid}/timeline")
def timeline(cid:str,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection() as db:
        row=row_for(db,cid)
        actor=authorize(row,authorization,x_case_token)
        from .tickets import children
        data=ticket_detail(db,row,staff_view=actor!="citizen")
        from .oversight import reviews
        data["verification"]=reviews(db,cid)
        data["children"]=children(db,cid,actor)
        if any(c["status"]!="withdrawn" for c in data["children"]):
            complete=all(c["status"] in {"verified","withdrawn"} for c in children(db,cid,"citizen"))
            data["case_status"]="verified" if complete else "child_tickets_in_progress"
        from .cases import read_answers
        data["required_work"]=[dict(r) for r in db.execute("SELECT a.department,r.due,r.state FROM required_assistance r JOIN assistance a ON a.id=r.request_id WHERE a.incident_id=?",(row["incident_id"],))]
        data["intake_answers"]=[a.model_dump() for a in read_answers(db,cid)]
        source=db.execute("""SELECT channel,method,preferred_language,location_source,original_transcript,audio_event
            FROM intake_sources WHERE case_id=?""",(cid,)).fetchone()
        data["intake_source"]=dict(source) if source else None
        return data


def clean_photo(value,*,max_bytes=2*1024*1024,max_pixels=8_000_000):
    if not value:
        return None
    try:
        raw = base64.b64decode(value,validate=True)
        if len(raw)>max_bytes:
            raise ValueError()
        with Image.open(io.BytesIO(raw),formats=("JPEG","PNG")) as image:
            if image.width*image.height>max_pixels or getattr(image,"is_animated",False):
                raise ValueError()
            image.thumbnail((1500,1500))
            clean = ImageOps.exif_transpose(image).convert("RGB")
            buffer = io.BytesIO()
            clean.save(buffer,format="JPEG",quality=80)
            return buffer.getvalue()
    except (ValueError,OSError,binascii.Error,UnidentifiedImageError,Image.DecompressionBombError) as exc:
        raise HTTPException(422,f"Choose a single JPEG or PNG up to {max_bytes//1048576} MiB and {max_pixels//1000000} megapixels.") from exc


@router.post("/cases/{cid}/evidence")
def upload(cid:str,body:Evidence,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection() as db:
        authorize(row_for(db,cid),authorization,x_case_token)
    photo=clean_photo(body.image)
    with connection(True) as db:
        actor=authorize(row_for(db,cid),authorization,x_case_token)
        return save_evidence(db,cid,actor,body,photo)


def save_evidence(db,cid,actor,body,photo):
    eid="EV-"+(uuid5(body.upload_id,cid+actor).hex if body.upload_id else uuid4().hex)
    existing=db.execute("SELECT caption,jpeg FROM case_evidence WHERE id=? AND case_id=?",(eid,cid)).fetchone()
    if existing:
        if existing["caption"]!=body.caption or existing["jpeg"]!=photo:
            raise HTTPException(409,"This upload receipt belongs to different evidence.")
        return {"id":eid}
    if db.execute("SELECT count(*) FROM case_evidence WHERE case_id=?",(cid,)).fetchone()[0]>=24:
        raise HTTPException(409,"Evidence limit reached for this case.")
    db.execute("INSERT INTO case_evidence(id,case_id,at,actor,caption,jpeg) VALUES(?,?,?,?,?,?)",
               (eid,cid,time.time(),actor,body.caption,photo))
    if photo:
        from hashlib import sha256
        db.execute("INSERT INTO image_fingerprints VALUES(?,?,?)",(eid,cid,sha256(photo).hexdigest()))
    audit(db,cid,"evidence_added",actor,evidence_refs=[eid],decision=eid,reason="Case evidence submitted.")
    if actor=="citizen":
        row=row_for(db,cid)
        raise_signal(db,row,body.caption,actor)
        category=json.loads(row["current"] or "{}").get("category")
        if category and row["location_id"]:
            proposals=link_candidates(db,row,category)
            if proposals!=json.loads(row["candidates"]):
                db.execute("UPDATE triage_cases SET candidates=?,revision=revision+1 WHERE id=?",(dump(proposals),cid))
                audit(db,cid,"links_updated","rules",candidates=proposals,evidence_refs=[eid],reason="Citizen evidence updated.")
    return {"id":eid}


@router.get("/cases/{cid}/evidence/{eid}")
def photo(cid:str,eid:str,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection() as db:
        row=row_for(db,cid)
        authorize(row,authorization,x_case_token)
        item=db.execute("""SELECT jpeg FROM case_evidence WHERE id=? AND (case_id=? OR id IN
                        (SELECT evidence_id FROM case_shared_evidence WHERE case_id=?))""",(eid,cid,cid)).fetchone()
        if not item or item[0] is None:
            raise HTTPException(404,"Photo unavailable.")
        return Response(item[0],media_type="image/jpeg",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


def raise_signal(db,row,note,actor):
    findings,flags=safety(note)
    if not findings:
        return
    previous=json.loads(row["safety"])
    marks=list(dict.fromkeys(previous+[f[0] for f in findings]))
    w=work(db,row["incident_id"])
    if marks==previous and row["stage"]=="urgent_review" and w["status"] not in {"verified","awaiting_feedback"}:
        return
    current=json.loads(row["current"] or "null")
    if current:
        current["urgency"]="P1"
        current["emergency_indicators"]=marks
        current["uncertainty"]=list(dict.fromkeys(current.get("uncertainty",[])+flags+["updated_hazard_requires_review"]))
    db.execute("""UPDATE triage_cases SET safety=?,current=?,stage=CASE WHEN current IS NULL THEN stage ELSE 'urgent_review' END,
                  reviewed=0,revision=revision+1 WHERE id=?""",(dump(marks),dump(current) if current else None,row["id"]))
    if w["status"] in {"verified","awaiting_feedback"}:
        db.execute("UPDATE incident_work SET status='escalated',revision=revision+1 WHERE incident_id=?",(row["incident_id"],))
        for member in members(db,row["incident_id"]):
            event(db,member["id"],"system","issue_escalated","An updated report requires urgent staff review.")
            audit(db,member["id"],"status_updated","system",entity_type="incident",entity_id=row["incident_id"],
                  previous=w["status"],decision="escalated",reason="Additional evidence indicates possible danger.")
    audit(db,row["id"],"emergency_escalated",actor,indicators=marks,uncertainty=flags,
          previous={"stage":row["stage"],"indicators":previous},decision="urgent_review",reason="New report of immediate danger.")


@router.post("/cases/{cid}/message")
def message(cid:str,body:Message,x_case_token:str=Header(default="")):
    with connection(True) as db:
        row=row_for(db,cid)
        owner(row,x_case_token)
        ref=event(db,cid,"citizen","message",body.note)
        audit(db,cid,"citizen_update","citizen",evidence_refs=[f"event:{ref}"],decision=f"event:{ref}",reason_ref=f"event:{ref}")
        raise_signal(db,row,body.note,"citizen")
        return {"saved":True}


class Interpretation(Form):
    source_event: int | None = Field(default=None,ge=1)
    translation: str = Field(min_length=1,max_length=1000)
    target_language: Literal["en","hi","awa","bho","hinglish"]


@router.post("/officer/cases/{cid}/interpret")
def interpret(cid:str,body:Interpretation,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        row=scoped(actor,row_for(db,cid))
        original=row["text"]
        source="report:"+cid
        if body.source_event is not None:
            item=db.execute("SELECT note FROM case_events WHERE case_id=? AND id=? AND actor='citizen'",
                            (cid,body.source_event)).fetchone()
            if not item:
                raise HTTPException(422,"Choose a citizen message belonging to this case.")
            original=item["note"]
            source=f"event:{body.source_event}"
        ref=event(db,cid,actor,"staff_interpretation",original,body.translation,body.target_language)
        audit(db,cid,"interpretation_added",actor,evidence_refs=[source,f"event:{ref}"],decision=f"event:{ref}",reason_ref=source)
        raise_signal(db,row,body.translation,actor)
        return {"saved":True}


@router.post("/officer/cases/{cid}/action")
def transition(cid:str,body:Action,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        row=scoped(actor,row_for(db,cid))
        iid=row["incident_id"]
        if db.execute("SELECT 1 FROM withdrawn_tickets WHERE child=?",(cid,)).fetchone():
            raise HTTPException(409,"This child ticket was withdrawn after review.")
        if body.action not in {"message","clarify","approve_brief"} and db.execute("SELECT 1 FROM active_child_tickets WHERE parent=?",(cid,)).fetchone():
            raise HTTPException(409,"Apply this action to an individual child ticket.")
        linked=members(db,iid)
        for item in linked:
            scoped(actor,item)
        w=work(db,iid)
        if body.revision != w["revision"]:
            raise HTTPException(409,"Incident changed. Refresh and review.")
        status,assignee,cycle=w["status"],w["assignee"],w["cycle"]
        desk=json.loads(row["current"] or "{}").get("suggested_department")
        action=body.action
        kind={"accept":"assignment_accepted","assign":"officer_assigned","progress":"status_updated",
              "clarify":"clarification_requested","transfer":"department_transferred","resolve":"resolution_submitted",
              "escalate":"emergency_escalated" if row["safety"]!="[]" else "issue_escalated",
              "reopen":"complaint_reopened","approve_brief":"officer_approved_action","message":"staff_message",
              "verify":"complaint_verified","reject":"complaint_rejected"}[action]
        if status=="rejected" and action not in {"message","reopen"}:
            raise HTTPException(409,"Reopen this decision before taking further work actions.")
        if action=="reject":
            if profile(actor) not in {"department_supervisor","state_administrator"}:
                raise HTTPException(403,"Supervisor review required.")
            if status not in {"new","under_review","clarification_required","transferred"} or any(m["safety"]!="[]" for m in linked):
                raise HTTPException(409,"Active repairs and possible emergencies require officer review.")
            status="rejected"
        elif action=="verify":
            if status not in {"new","under_review","clarification_required","transferred"}:
                raise HTTPException(409,"This incident has already progressed beyond intake.")
            status="intake_verified"
        elif action=="clarify" and status in {"new","under_review","transferred","intake_verified"}:
            status="clarification_required"
        if action in {"accept","assign"}:
            if (not desk and not (action=="accept" and profile(actor)=="central_grievance_officer")) or status in {"awaiting_feedback","verified"}:
                raise HTTPException(409,"Review routing or reopen the incident before assignment.")
            assignee=body.assignee or actor
            status="acknowledged" if action=="accept" else "assigned"
        elif action=="transfer":
            if status in {"awaiting_feedback","verified"} or not body.department or body.department==desk or any(
                    body.department not in desks(body.category,m["location_id"]) for m in linked):
                raise HTTPException(422,"Choose a different eligible department for all linked cases.")
            assignee,status=None,"transferred"
            for m in linked:
                current=json.loads(m["current"] or "{}")
                db.execute("""UPDATE triage_cases SET current=?,stage='reviewed',reviewed=1,lease=NULL,lease_until=NULL,
                           revision=revision+1 WHERE id=?""",(dump({**current,"category":body.category,
                           "suggested_department":body.department}),m["id"]))
        elif action in {"progress","resolve"}:
            if status not in ACTIVE or not assignee:
                raise HTTPException(409,"Assign a responsible officer before recording work.")
            status="in_progress"
            if action=="resolve":
                if db.execute("SELECT 1 FROM required_assistance r JOIN assistance a ON a.id=r.request_id WHERE a.incident_id=? AND r.state='open'",(iid,)).fetchone():
                    raise HTTPException(409,"Complete required supporting work or record a supervisor exception before resolution.")
                attached=db.execute("""UPDATE case_evidence SET incident_id=?,cycle=? WHERE id=? AND case_id=?
                             AND actor!='citizen' AND incident_id IS NULL AND (jpeg IS NOT NULL OR (length(trim(caption))>=16 AND instr(trim(caption),' ')>0))""",(iid,cycle+1,body.evidence_id,cid)).rowcount
                if not attached:
                    raise HTTPException(422,"Attach a fresh officer photo with a caption or a field note describing the work and its observed result.")
                status,cycle="awaiting_feedback",cycle+1
        elif action=="reopen":
            if status not in {"awaiting_feedback","verified","rejected"}:
                raise HTTPException(409,"Choose a submitted repair to reopen.")
            status="reopened"
        elif action=="escalate":
            if status=="verified":
                raise HTTPException(409,"Reopen the issue before escalating.")
            status="escalated"
        elif action=="approve_brief" and row["safety"]=="[]" and json.loads(row["current"] or "{}").get("urgency")!="P1":
            raise HTTPException(422,"Select an emergency for brief approval.")
        if bool(body.translated)!=bool(body.target_language):
            raise HTTPException(422,"A translated message needs its target language.")
        db.execute("""INSERT INTO incident_work VALUES(?,?,?,?,?,?) ON CONFLICT(incident_id) DO UPDATE SET
                   status=excluded.status,assignee=excluded.assignee,first_review=COALESCE(first_review,excluded.first_review),
                   cycle=excluded.cycle,revision=excluded.revision""",
                   (iid,status,assignee,time.time(),cycle,w["revision"]+1))
        if action in {"accept","assign"}:
            for m in linked:
                db.execute("""UPDATE triage_cases SET stage='reviewed',reviewed=1,revision=revision+1,lease=NULL,
                           lease_until=NULL WHERE id=?""",(m["id"],))
        affected=[row] if action in {"clarify","message","approve_brief"} else linked
        correlation=uuid4().hex
        for m in affected:
            if action=="resolve":
                db.execute("INSERT INTO case_shared_evidence VALUES(?,?)",(m["id"],body.evidence_id))
            ref=event(db,m["id"],actor,kind,body.note,body.translated,body.target_language)
            audit(db,m["id"],kind,actor,entity_type="incident",entity_id=iid,
                  previous={"status":w["status"],"assignee":w["assignee"],"department":desk},
                  decision={"status":status,"assignee":assignee,"department":body.department or desk},
                  evidence_refs=[f"event:{ref}"]+([body.evidence_id] if action=="resolve" else []),
                  reason_ref=f"event:{ref}",correlation_id=correlation)
        return work(db,iid)


@router.post("/cases/{cid}/feedback")
def feedback(cid:str,body:Feedback,x_case_token:str=Header(default="")):
    with connection(True) as db:
        row=row_for(db,cid)
        owner(row,x_case_token)
        return record_feedback(db,row,body)


def record_feedback(db,row,body):
    """Apply a receipt owner's feedback in the caller's authorized transaction."""
    cid=row["id"]
    iid=row["incident_id"]
    w=work(db,iid)
    if w["cycle"]!=body.cycle or w["status"] not in {"awaiting_feedback","verified","reopened"}:
        raise HTTPException(409,"This repair is unavailable for feedback.")
    existing=db.execute("SELECT * FROM case_feedback WHERE case_id=? AND incident_id=? AND cycle=?",
                        (cid,iid,body.cycle)).fetchone()
    if existing and not(existing["outcome"]=="confirmed" and body.outcome=="disputed"):
        raise HTTPException(409,"Feedback was already saved for this repair.")
    if body.outcome=="disputed" and len(body.note)<3:
        raise HTTPException(422,"Describe what still needs attention.")
    db.execute("""INSERT INTO case_feedback(case_id,incident_id,cycle,at,outcome,rating,note) VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(case_id,incident_id,cycle) DO UPDATE SET at=excluded.at,outcome=excluded.outcome,
               rating=excluded.rating,note=excluded.note""",(cid,iid,body.cycle,time.time(),body.outcome,body.rating,body.note))
    ref=event(db,cid,"citizen","feedback_"+body.outcome,body.note or body.outcome)
    audit(db,cid,"citizen_feedback_received","citizen",decision={"outcome":body.outcome,"rating":body.rating,"cycle":body.cycle},
          previous={"outcome":existing["outcome"],"rating":existing["rating"]} if existing else None,evidence_refs=[f"event:{ref}"],reason_ref=f"event:{ref}")
    status=w["status"]
    if body.outcome=="disputed":
        status="reopened"
        audit(db,cid,"complaint_reopened","citizen",entity_type="incident",entity_id=iid,
              previous=w["status"],decision=status,reason_ref=f"event:{ref}")
    elif w["status"]!="reopened" and db.execute("""SELECT count(*) FROM case_feedback WHERE incident_id=? AND cycle=? AND outcome='confirmed'""",
                    (iid,body.cycle)).fetchone()[0]==len(members(db,iid)):
        status="verified"
    db.execute("UPDATE incident_work SET status=?,revision=revision+1 WHERE incident_id=?",(status,iid))
    if status!=w["status"]:
        for m in members(db,iid):
            event(db,m["id"],"system","incident_"+status,"Coordinated repair status updated.")
            audit(db,m["id"],"status_updated","system",entity_type="incident",entity_id=iid,previous=w["status"],decision=status,
                  reason="Repair feedback changed the incident status.")
    raise_signal(db,row,body.note,"citizen")
    final=work(db,iid)["status"]
    from .contributions import closed
    if final=="verified":closed(db,members(db,iid),body.cycle)
    db.execute("""INSERT INTO feedback_reviews(case_id,incident_id,cycle,outcome) VALUES(?,?,?,?)
                  ON CONFLICT(case_id,incident_id,cycle) DO UPDATE SET outcome=excluded.outcome,state='pending',
                  reviewed_by=NULL,example=NULL""",(cid,iid,body.cycle,body.outcome))
    return {"status":final}


@router.post("/officer/cases/{cid}/recognition")
def recognize(cid:str,body:Recognition,authorization:str=Header(default="")):
    actor=staff(authorization,reviewer=True)
    with connection(True) as db:
        row=row_for(db,cid)
        w=work(db,row["incident_id"])
        ev=db.execute("SELECT * FROM case_evidence WHERE id=? AND case_id=? AND actor='citizen'",(body.evidence_id,cid)).fetchone()
        if (not ev or row["safety"]!="[]" or json.loads(row["original"] or "{}").get("urgency")=="P1"
                or json.loads(row["current"] or "{}").get("urgency")=="P1" or w["status"]!="verified"):
            raise HTTPException(422,"Recognition requires a verified civic repair and useful citizen evidence.")
        from .contributions import points
        value=points("reviewed_evidence")
        if not db.execute("INSERT OR IGNORE INTO case_recognition VALUES(?,?,?,?,0)",(cid,ev["id"],time.time(),value)).rowcount:
            raise HTTPException(409,"This contribution already has recognition.")
        ref=event(db,cid,actor,"recognition_approved",body.reason)
        audit(db,cid,"recognition_approved",actor,decision={"points":value},evidence_refs=[ev["id"],f"event:{ref}"],reason_ref=f"event:{ref}")
        return {"points":value}


@router.post("/cases/{cid}/recognition-consent")
def recognition_consent(cid:str,body:Consent,x_case_token:str=Header(default="")):
    with connection(True) as db:
        owner(row_for(db,cid),x_case_token)
        if not db.execute("UPDATE case_recognition SET public=? WHERE case_id=?",(body.public,cid)).rowcount:
            raise HTTPException(409,"No verified contribution yet.")
        audit(db,cid,"recognition_consent","citizen",decision=body.public)
        return {"public":body.public}
