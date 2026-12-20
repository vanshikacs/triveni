"""Opt-in local infrastructure observations. Receipt credentials never grant community identity."""
import asyncio
import hashlib
import json
import re
import time
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query, Response
from pydantic import Field
from .accounts import citizen_alias
from .cases import audit, connection, desk_areas, profile, row_for, scoped, staff
from .intelligence import locations
from .operations import Form, clean_photo

router=APIRouter(prefix="/api",tags=["Local civic activity"])
TITLES={"road":"Road condition","sanitation":"Sanitation issue","water":"Water infrastructure",
        "streetlight":"Streetlight issue","power":"Power infrastructure"}
SAFE_SUMMARIES={"road":"Possible road surface damage.","sanitation":"Possible waste accumulation.","water":"Possible water infrastructure fault.",
                "streetlight":"Possible lighting fixture fault.","power":"Possible power infrastructure fault."}
MILESTONES={"assignment_accepted","officer_assigned","status_updated","complaint_reopened",
            "resolution_submitted","department_transferred","complaint_verified","complaint_rejected"}
PRIVATE_CONTEXT=re.compile(r"\b(?:assault|abuse|harass\w*|stalk\w*|rape|domestic violence|patient|medical record|suicid\w*|sexual|blackmail)\b|उत्पीड़न|छेड़छाड़|बलात्कार|घरेलू हिंसा|आत्महत्या",re.I)
AUDIENCE=""" FROM local_notices n JOIN local_issues i ON i.id=n.issue AND i.visible=1 AND i.locality=n.locality
 JOIN local_preferences p ON p.alias=n.alias AND p.enabled=1 AND p.locality=i.locality
 WHERE n.alias=? """

def on_case_event(db,cid,action,seq):
    if action in {"assignment_accepted","officer_assigned","resolution_submitted","clarification_requested","complaint_reopened"}:
        db.execute("""INSERT OR IGNORE INTO receipt_push_jobs(event,alias,endpoint,state)
            SELECT ?,w.alias,d.endpoint,'pending' FROM citizen_wallet w JOIN citizen_sessions s ON s.alias=w.alias
            JOIN local_push_devices d ON s.hash=d.session JOIN receipt_push_devices r ON r.endpoint=d.endpoint
            WHERE w.case_id=coalesce((SELECT parent FROM child_tickets WHERE child=?),?) AND s.expires>?""",
            (seq,cid,cid,time.time()))
    # Recheck safety on every case event, including later citizen clarifications.
    issue=db.execute("SELECT * FROM local_issues WHERE case_id=?",(cid,)).fetchone()
    if not issue:return
    row=row_for(db,cid)
    decision=json.loads(row["current"] or "{}")
    category=decision.get("category")
    locality=row["location_id"]
    permitted=bool(not issue["held"] and locality in locations() and category in TITLES
                   and (decision.get("suggested_department") or profile("officer")=="central_grievance_officer")
                   and row["safety"]=="[]" and decision.get("urgency")!="P1"
                   and not PRIVATE_CONTEXT.search(row["text"]))
    if not permitted:
        if issue["visible"]:
            db.execute("UPDATE local_issues SET visible=0,photo_approved=0 WHERE id=?",(issue["id"],))
        return
    changed=not issue["visible"] or (category,locality)!=(issue["category"],issue["locality"])
    if changed:
        db.execute("UPDATE local_issues SET visible=1,locality=?,category=?,photo_approved=0 WHERE id=?",
                   (locality,category,issue["id"]))
        action="community_issue_published"
        seq=audit(db,cid,action,"system",decision={"category":category,"locality":locality})
    elif action not in MILESTONES:return
    inserted=db.execute("""INSERT OR IGNORE INTO local_notices(alias,issue,locality,action,event,created)
        SELECT alias,?,?,?,?,? FROM local_preferences WHERE enabled=1 AND locality=?
        AND alias NOT IN (SELECT alias FROM citizen_wallet WHERE case_id=?)""",
        (issue["id"],locality,action,seq,time.time(),locality,cid)).rowcount
    db.execute("""INSERT OR IGNORE INTO local_push_jobs(notice,endpoint,state)
        SELECT n.id,d.endpoint,'pending' FROM local_notices n JOIN citizen_sessions s ON s.alias=n.alias
        JOIN local_push_devices d ON s.hash=d.session WHERE n.event=? AND s.expires>?""",(seq,time.time()))
    if inserted:audit(db,cid,"local_notifications_created","system",decision={"count":inserted,"event":seq})

class Preference(Form):
    locality:str=Field(max_length=90)
    enabled:bool

@router.post("/citizen/local/preferences")
def subscribe(body:Preference,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        if body.locality not in locations():raise HTTPException(422,"Choose a listed locality.")
        db.execute("""INSERT INTO local_preferences VALUES(?,?,?) ON CONFLICT(alias) DO UPDATE SET
                      locality=excluded.locality,enabled=excluded.enabled""",(alias,body.locality,body.enabled))
    return {"saved":True}

@router.get("/citizen/local")
def inbox(before:int=Query(default=0,ge=0),authorization:str=Header(default="")):
    from .web_push import public_key
    with connection() as db:
        alias=citizen_alias(db,authorization)
        prefs=db.execute("SELECT locality,enabled FROM local_preferences WHERE alias=?",(alias,)).fetchone()
        items=[dict(r) for r in db.execute("""SELECT n.id,n.issue,n.action,n.seen,n.created,i.category,i.locality"""+
              AUDIENCE+" AND (?=0 OR n.id<?) ORDER BY n.id DESC LIMIT 101",(alias,before,before))]
        unread=db.execute("SELECT count(*)"+AUDIENCE+" AND n.seen=0",(alias,)).fetchone()[0]
    return {"preferences":dict(prefs) if prefs else None,"unread":unread,"items":items[:100],
            "next_before":items[99]["id"] if len(items)>100 else None,"push_key":public_key()}

class Seen(Form):
    seen:bool

class Through(Form):
    through:int=Field(ge=1)

@router.post("/citizen/local/read-through")
def read_through(body:Through,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        db.execute("UPDATE local_notices SET seen=1 WHERE id IN (SELECT n.id"+AUDIENCE+" AND n.id<=?)",(alias,body.through))
    return {"saved":True}

@router.post("/citizen/local/notices/{nid}")
def mark(nid:int,body:Seen,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        if not db.execute("UPDATE local_notices SET seen=? WHERE id=? AND alias=?",(body.seen,nid,alias)).rowcount:
            raise HTTPException(404,"Notification unavailable.")
    return {"seen":body.seen}

def visible_issue(db,alias,iid):
    row=db.execute("""SELECT i.*,c.received,coalesce(w.status,'new') status,c.run_info,c.current,
       EXISTS(SELECT 1 FROM triage_log l WHERE l.case_id=c.id AND l.action IN ('officer_decision','department_transferred')) reviewed
       FROM local_issues i JOIN local_preferences p ON p.locality=i.locality AND p.enabled=1
       JOIN triage_cases c ON c.id=i.case_id LEFT JOIN incident_work w ON w.incident_id=c.incident_id
       WHERE p.alias=? AND i.id=? AND i.visible=1 AND EXISTS(
        SELECT 1 FROM local_notices n WHERE n.alias=p.alias AND n.issue=i.id AND n.locality=i.locality)""",(alias,iid)).fetchone()
    if not row:raise HTTPException(404,"Local issue unavailable.")
    return row

@router.get("/citizen/local/issues/{iid}")
def issue_detail(iid:str,authorization:str=Header(default="")):
    with connection() as db:
        alias=citizen_alias(db,authorization)
        row=visible_issue(db,alias,iid)
        mine=db.execute("""SELECT kind,comment,state,revision,photo IS NOT NULL photo FROM local_contributions
                           WHERE issue=? AND alias=?""",(iid,alias)).fetchone()
        counts=dict(db.execute("""SELECT kind,count(*) FROM local_contributions WHERE issue=?
                       AND state IN ('pending','reviewed') GROUP BY kind""",(iid,)))
        origin="officer_review" if row["reviewed"] else "rules" if json.loads(row["run_info"] or "{}").get("fallback") else "ai"
        suggested=json.loads(row["current"] or "{}").get("local_summary")
        visual_summary=suggested if origin=="ai" and suggested in {SAFE_SUMMARIES[row["category"]],"Nature of the issue is uncertain."} else None
        return {"id":iid,"title":TITLES[row["category"]],"category":row["category"],"locality":locations()[row["locality"]]["name"],
                "visual_summary":visual_summary,
                "source":origin,"status":row["status"],"received":row["received"],"photo":bool(row["photo_approved"]),
                "counts":counts,"mine":dict(mine) if mine else None}

@router.get("/citizen/local/issues/{iid}/photo")
def local_image(iid:str,authorization:str=Header(default="")):
    with connection() as db:
        row=visible_issue(db,citizen_alias(db,authorization),iid)
        image=db.execute("""SELECT e.jpeg FROM intake_photos p JOIN case_evidence e ON e.id=p.evidence_id
                            WHERE p.case_id=?""",(row["case_id"],)).fetchone() if row["photo_approved"] else None
        if not image:raise HTTPException(404,"Reviewed photograph unavailable.")
        return Response(image[0],media_type="image/jpeg")

class Contribution(Form):
    kind:Literal["observed","information","dispute","unsure"]
    comment:str=Field(default="",max_length=600)
    photo:str|None=Field(default=None,max_length=2796204)
    revision:int=Field(ge=0)
    withdraw:bool=False
    remove_photo:bool=False

@router.post("/citizen/local/issues/{iid}/contribution")
def contribute(iid:str,body:Contribution,authorization:str=Header(default="")):
    with connection() as db:visible_issue(db,citizen_alias(db,authorization),iid)
    photo=clean_photo(body.photo)
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        issue=visible_issue(db,alias,iid)
        old=db.execute("SELECT * FROM local_contributions WHERE issue=? AND alias=?",(iid,alias)).fetchone()
        if old and not body.remove_photo and photo is None:photo=old["photo"]
        state="withdrawn" if body.withdraw else "pending"
        comment="" if body.withdraw else body.comment
        if body.withdraw:photo=None
        if old and (body.kind,comment,photo,state)==tuple(old[k] for k in ("kind","comment","photo","state")):
            return {"revision":old["revision"]}
        if (old["revision"] if old else 0)!=body.revision:raise HTTPException(409,"Observation changed. Reopen it before editing.")
        if body.withdraw and not old:raise HTTPException(409,"No observation to withdraw.")
        now=time.time()
        if db.execute("""SELECT count(*) FROM triage_log WHERE actor='community' AND at>? AND
                        json_extract(payload,'$.author_ref')=(SELECT reference FROM citizen_identity WHERE alias=?)""",
                        (now-60,alias)).fetchone()[0]>=10:raise HTTPException(429,"Please wait before contributing again.")
        rev=body.revision+1
        db.execute("""INSERT INTO local_contributions(issue,alias,kind,comment,photo,state,updated,created,revision)
            VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(issue,alias) DO UPDATE SET kind=excluded.kind,comment=excluded.comment,
            photo=excluded.photo,state=excluded.state,updated=excluded.updated,revision=excluded.revision""",
            (iid,alias,body.kind,comment,photo,state,now,now,rev))
        ref=db.execute("SELECT reference FROM citizen_identity WHERE alias=?",(alias,)).fetchone()[0]
        audit(db,issue["case_id"],"community_contribution_updated" if old else "community_contribution_created",
              "community",source="community-reported",author_ref=ref,previous=old["state"] if old else None,
              decision={"kind":body.kind,"state":state,"revision":rev})
    return {"revision":rev}

@router.get("/officer/cases/{cid}/local")
def officer_detail(cid:str,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        scoped(actor,row_for(db,cid))
        issue=db.execute("SELECT id,visible,photo_approved,held FROM local_issues WHERE case_id=?",(cid,)).fetchone()
        rows=[dict(r) for r in db.execute("""SELECT k.id,k.kind,k.comment,k.state,k.updated,k.revision,
            k.photo IS NOT NULL photo,u.reference FROM local_contributions k JOIN local_issues i ON i.id=k.issue
            JOIN citizen_identity u ON k.alias=u.alias WHERE i.case_id=? ORDER BY k.updated DESC""",(cid,))]
        photo=db.execute("SELECT mime,length(original) bytes FROM intake_photos WHERE case_id=?",(cid,)).fetchone()
        visual=db.execute("SELECT * FROM photo_assessments WHERE case_id=?",(cid,)).fetchone()
        return {"issue":dict(issue) if issue else None,"contributions":rows,"photo":dict(photo) if photo else None,
                "visual":dict(visual) if visual else None}

@router.get("/officer/cases/{cid}/local/evidence/{eid}")
def contributed_image(cid:str,eid:int,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        scoped(actor,row_for(db,cid))
        r=db.execute("""SELECT k.photo FROM local_contributions k JOIN local_issues i ON k.issue=i.id
                        WHERE i.case_id=? AND k.id=? AND k.state!='withdrawn'""",(cid,eid)).fetchone()
        if not r or not r[0]:raise HTTPException(404,"Photograph unavailable.")
        return Response(r[0],media_type="image/jpeg")

@router.get("/officer/cases/{cid}/local/original")
def original_photo(cid:str,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        scoped(actor,row_for(db,cid))
        row=db.execute("SELECT mime,original FROM intake_photos WHERE case_id=?",(cid,)).fetchone()
        if not row:raise HTTPException(404,"Original photograph unavailable.")
        return Response(row["original"],media_type=row["mime"],headers={"Content-Disposition":"attachment"})

class Moderation(Form):
    action:Literal["reviewed","flagged","hold","release","approve_photo","hide_photo","recognize"]
    reason:str=Field(min_length=5,max_length=240)
    contribution:int|None=None
    revision:int|None=None

@router.post("/officer/cases/{cid}/local/moderate")
def moderate(cid:str,body:Moderation,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        scoped(actor,row_for(db,cid))
        issue=db.execute("SELECT * FROM local_issues WHERE case_id=?",(cid,)).fetchone()
        if not issue:raise HTTPException(404,"Local issue unavailable.")
        if body.action=="recognize":
            if profile(actor) not in {"department_supervisor","state_administrator"}:raise HTTPException(403,"Supervisor review required.")
            record=db.execute("""SELECT k.id,k.revision,c.incident_id FROM local_contributions k JOIN local_issues i ON i.id=k.issue
                JOIN triage_cases c ON c.id=i.case_id JOIN incident_work w ON w.incident_id=c.incident_id
                WHERE k.id=? AND i.case_id=? AND k.revision=? AND k.state='reviewed' AND w.status='verified'
                AND (length(k.comment)>0 OR k.photo IS NOT NULL)""",(body.contribution,cid,body.revision)).fetchone()
            if not record:raise HTTPException(409,"A closed repair and independently reviewed supporting information are required.")
            if not db.execute("SELECT 1 FROM observation_awards WHERE contribution=? AND revision=?",tuple(record)[:2]).fetchone():
                seq=audit(db,cid,"community_evidence_recognized",actor,decision={"contribution":record[0],"revision":record[1],"points":1},reason=body.reason)
                db.execute("INSERT INTO observation_awards VALUES(?,?,?,?)",(*record,seq))
            return {"saved":True}
        if body.action in {"reviewed","flagged"}:
            if not db.execute("""UPDATE local_contributions SET state=?,revision=revision+1,updated=? WHERE id=?
                    AND issue=? AND revision=? AND state!='withdrawn'""",
                    (body.action,time.time(),body.contribution,issue["id"],body.revision)).rowcount:
                raise HTTPException(409,"Observation changed.")
        elif body.action in {"hold","release"}:
            db.execute("UPDATE local_issues SET held=? WHERE case_id=?",(body.action=="hold",cid))
        else:
            if not issue["visible"] or not db.execute("SELECT 1 FROM intake_photos WHERE case_id=?",(cid,)).fetchone():
                raise HTTPException(409,"No eligible intake photograph.")
            db.execute("UPDATE local_issues SET photo_approved=? WHERE case_id=?",(body.action=="approve_photo",cid))
        audit(db,cid,"local_visibility_reviewed",actor,decision=body.action,reason=body.reason,
              evidence_refs=[str(body.contribution)] if body.contribution else [])
    return {"saved":True}

def version(db,authorization,audience):
    if audience=="staff":
        actor=staff(authorization)
        predicate="1=1"
        args=[]
        if actor.startswith("desk/"):
            if profile(actor)!="district_administrator":
                predicate="json_extract(c.current,'$.suggested_department')=?"
                args.append(actor.split("/")[1])
            areas=desk_areas(actor)
            if areas:
                predicate+=" AND c.location_id IN (SELECT value FROM json_each(?))"
                args.append(json.dumps(areas))
        value=db.execute("SELECT max(l.seq),count(DISTINCT c.id) FROM triage_cases c JOIN triage_log l ON l.case_id=c.id WHERE "+predicate,args).fetchone()
    else:
        alias=citizen_alias(db,authorization)
        value=db.execute("""SELECT (SELECT max(l.seq) FROM citizen_wallet w JOIN triage_log l ON w.case_id=l.case_id WHERE w.alias=?),
            (SELECT max(n.id) """+AUDIENCE+"""),(SELECT sum(n.seen) """+AUDIENCE+"""),
            (SELECT sum(k.revision) FROM local_contributions k JOIN local_issues i ON i.id=k.issue
             JOIN local_preferences p ON p.locality=i.locality WHERE p.enabled=1 AND p.alias=? AND i.visible=1
             AND EXISTS(SELECT 1 FROM local_notices n WHERE n.issue=i.id AND n.alias=p.alias)),
            (SELECT count(*) FROM local_issues i JOIN local_preferences p ON p.locality=i.locality
             WHERE p.enabled=1 AND p.alias=? AND i.visible=1 AND i.photo_approved=1
             AND EXISTS(SELECT 1 FROM local_notices n WHERE n.issue=i.id AND n.alias=p.alias))""",(alias,)*5).fetchone()
    return hashlib.sha256(str(tuple(value)).encode()).hexdigest()[:24]

@router.get("/live/{audience}")
async def changes(audience:Literal["staff","citizen"],after:str=Query(default="",max_length=32),
                  wait:int=Query(default=12,ge=0,le=15),authorization:str=Header(default="")):
    until=time.monotonic()+wait
    while True:
        with connection() as db:cursor=version(db,authorization,audience)
        if cursor!=after or time.monotonic()>=until:return {"cursor":cursor}
        await asyncio.sleep(.65)
