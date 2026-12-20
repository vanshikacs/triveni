"""Private contributor standings and explicitly reviewed, de-identified outcome examples."""
import json
import os
import time
from collections import defaultdict
from typing import Literal
from fastapi import APIRouter, Header, HTTPException
from .cases import audit, connection, digest, row_for, staff
from .governance import district
from .operations import Form, work
from pydantic import Field
from .accounts import citizen_alias
from .score_policy import CITIZEN,weights,period

router=APIRouter(prefix="/api")
DEFAULT_POINTS={"verified_report":2,"helpful_feedback":1,"reviewed_evidence":5}

def points(kind):
    try:return max(0,min(100,int(os.getenv("TRIVENI_POINTS_"+kind.upper(),str(DEFAULT_POINTS[kind])))))
    except ValueError:return DEFAULT_POINTS[kind]

def credit(db,row,kind):
    value=points(kind)
    if value and db.execute("INSERT OR IGNORE INTO case_credits VALUES(?,?,?,?)",
                            (row["id"],kind,value,time.time())).rowcount:
        audit(db,row["id"],"contribution_credited","system",decision={"kind":kind,"points":value})

def closed(db,rows,cycle):
    for row in rows:
        d=json.loads(row["current"] or "{}")
        if not db.execute("SELECT 1 FROM case_feedback WHERE case_id=? AND incident_id=? AND cycle=? AND outcome='confirmed'",
                          (row["id"],row["incident_id"],cycle)).fetchone():continue
        integrity=db.execute("SELECT state FROM verification_reviews WHERE case_id=? AND state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1",(row["id"],)).fetchone()
        if integrity and integrity[0] not in {"genuine"}:continue
        # No points for collecting emergency evidence. A safe, remote confirmation can qualify.
        if row["safety"]=="[]" and d.get("urgency")!="P1" and row["reviewed"]:
            credit(db,row,"verified_report")
        credit(db,row,"helpful_feedback")

def qualified_credits(db):
    return db.execute("""WITH credits AS (
          SELECT case_id,kind,points,at FROM case_credits UNION ALL
          SELECT case_id,'reviewed_evidence',points,approved FROM eligible_case_recognition)
          SELECT w.alias,c.incident_id,c.location_id,x.kind,max(x.points) points,min(x.at) at,min(c.id) case_id
          FROM credits x JOIN triage_cases c ON c.id=x.case_id JOIN incident_work iw ON iw.incident_id=c.incident_id
          LEFT JOIN child_tickets t ON t.child=c.id JOIN citizen_wallet w ON w.case_id=coalesce(t.parent,c.id)
          WHERE iw.status='verified' AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
          AND coalesce((SELECT v.state FROM verification_reviews v WHERE v.case_id=c.id AND v.state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1),'genuine')='genuine'
          GROUP BY w.alias,c.incident_id,x.kind
          UNION ALL SELECT k.alias,c.incident_id,c.location_id,'verified_local_evidence',1,min(l.at),min(c.id)
          FROM observation_awards a JOIN local_contributions k ON k.id=a.contribution AND k.revision=a.revision
          JOIN local_issues i ON i.id=k.issue JOIN triage_cases c ON c.id=i.case_id AND c.incident_id=a.incident_id
          JOIN incident_work iw ON iw.incident_id=c.incident_id JOIN triage_log l ON l.seq=a.event
          WHERE k.state='reviewed' AND iw.status='verified' AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
          AND coalesce((SELECT v.state FROM verification_reviews v WHERE v.case_id=c.id AND v.state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1),'genuine')='genuine'
          GROUP BY k.alias,c.incident_id ORDER BY at DESC""")

@router.get("/citizen/contributions")
def standings(authorization:str=Header(default="")):
    with connection() as db:
        session=db.execute("SELECT alias FROM citizen_sessions WHERE hash=? AND expires>?",
                           (digest(authorization.removeprefix("Bearer ")),time.time())).fetchone()
        if not session:raise HTTPException(403,"Sign in to see your private standings.")
        alias=session[0];state=defaultdict(int);regions=defaultdict(lambda:defaultdict(int));history=[]
        # One credit per account, incident and activity. Preserve legacy manually reviewed awards.
        records=qualified_credits(db)
        for r in records:
            area=district(r["location_id"]) or "District unverified"
            state[r["alias"]]+=r["points"];regions[area][r["alias"]]+=r["points"]
            if r["alias"]==alias:
                item={k:r[k] for k in ("kind","points","at","case_id","incident_id")}
                if r["kind"]=="verified_local_evidence":
                    item.update(case_id="Local observation",incident_id="local-"+digest(r["incident_id"]+alias)[:20])
                history.append(item|{"district":area})
        def rank(group):
            return {"rank":1+sum(v>group[alias] for v in group.values()) if alias in group else None,"eligible":len(group)}
        n=len({r["incident_id"] for r in history})
        return {"points":state.get(alias,0),"verified_reports":len({r["incident_id"] for r in history if r["kind"]=="verified_report"}),"contributions":len(history),"resolved_incidents":n,"history":history,
                "state":rank(state),"districts":{k:rank(g) for k,g in regions.items() if alias in g},
                "badges":(["Verified contributor"] if n else [])+(["Community contributor"] if n>=5 else []),
                "quality":quality_profile(db,alias), "policy":{k:points(k) for k in DEFAULT_POINTS}}

class OutcomeReview(Form):
    decision:Literal["approved","excluded"]

@router.get("/officer/feedback-reviews")
def review_queue(authorization:str=Header(default="")):
    staff(authorization,reviewer=True)
    with connection() as db:
        return [dict(r) for r in db.execute("SELECT case_id,incident_id,cycle,outcome,state FROM feedback_reviews ORDER BY rowid DESC LIMIT 300")]

@router.post("/officer/feedback-reviews/{cid}/{iid}/{cycle}")
def review_feedback(cid:str,iid:str,cycle:int,body:OutcomeReview,authorization:str=Header(default="")):
    actor=staff(authorization,reviewer=True)
    with connection(True) as db:
        item=db.execute("SELECT * FROM feedback_reviews WHERE case_id=? AND incident_id=? AND cycle=?",(cid,iid,cycle)).fetchone()
        if not item:raise HTTPException(404,"Feedback review unavailable.")
        row=row_for(db,cid);original=json.loads(row["original"] or "{}");d=json.loads(row["current"] or "{}")
        example={"original_category":original.get("category"),"reviewed_category":d.get("category"),"urgency":d.get("urgency"),
                 "outcome":item["outcome"],"language":d.get("language"),"routing_changed":original.get("suggested_department")!=d.get("suggested_department")}
        db.execute("UPDATE feedback_reviews SET state=?,reviewed_by=?,example=? WHERE case_id=? AND incident_id=? AND cycle=?",
                   (body.decision,actor,json.dumps(example) if body.decision=="approved" else None,cid,iid,cycle))
        audit(db,cid,"feedback_example_reviewed",actor,decision=body.decision)
        return {"state":body.decision,"example":example if body.decision=="approved" else None}

DIMENSIONS=tuple(CITIZEN)
LEVELS=[(0,"Active Citizen"),(50,"Responsible Reporter"),(65,"Trusted Contributor"),(80,"Civic Champion"),(95,"Community Leader")]
MIN_REVIEWS=2

class QualityReview(Form):
    usefulness:int=Field(ge=0,le=4)
    accuracy:int=Field(ge=0,le=4)
    assistance:int=Field(ge=0,le=4)
    participation:int=Field(ge=0,le=4)
    reason:str=Field(min_length=10,max_length=400)
    revision:int=Field(ge=0)
    cycle:int=Field(gt=0)

@router.get("/officer/cases/{cid}/contribution-review")
def current_review(cid:str,authorization:str=Header(default="")):
    staff(authorization,reviewer=True)
    with connection() as db:
        row=row_for(db,cid);w=work(db,row["incident_id"])
        item=db.execute("SELECT * FROM contribution_reviews WHERE case_id=? AND incident_id=? AND cycle=?",
                        (cid,row["incident_id"],w["cycle"])).fetchone()
        return dict(item) if item else {"revision":0}

@router.post("/officer/cases/{cid}/contribution-review")
def rate_contribution(cid:str,body:QualityReview,authorization:str=Header(default="")):
    actor=staff(authorization,reviewer=True)
    with connection(True) as db:
        row=row_for(db,cid);iid=row["incident_id"];w=work(db,iid)
        vote=db.execute("SELECT outcome FROM case_feedback WHERE case_id=? AND incident_id=? AND cycle=?",(cid,iid,w["cycle"])).fetchone()
        integrity=db.execute("SELECT state FROM verification_reviews WHERE case_id=? AND state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1",(cid,)).fetchone()
        if w["status"]!="verified" or not vote or vote[0]!="confirmed" or row["safety"]!="[]" or any(json.loads(row[k] or "{}").get("urgency")=="P1" for k in ("original","current")) or integrity and integrity[0]!="genuine":
            raise HTTPException(422,"Review requires a confirmed civic outcome and settled integrity status.")
        if body.cycle!=w["cycle"]:raise HTTPException(409,"Refresh the repair cycle.")
        current=db.execute("SELECT revision FROM contribution_reviews WHERE case_id=? AND incident_id=? AND cycle=?",(cid,iid,w["cycle"])).fetchone()
        if body.revision!=(current[0] if current else 0):raise HTTPException(409,"Another review was saved. Refresh first.")
        values=[getattr(body,k) for k in DIMENSIONS]
        db.execute("""INSERT INTO contribution_reviews VALUES(?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(case_id,incident_id,cycle) DO UPDATE SET revision=excluded.revision,reviewed=excluded.reviewed,
                   actor=excluded.actor,usefulness=excluded.usefulness,accuracy=excluded.accuracy,assistance=excluded.assistance,
                   participation=excluded.participation,reason=excluded.reason""",
                   (cid,iid,w["cycle"],body.revision+1,time.time(),actor,*values,body.reason))
        audit(db,cid,"contribution_quality_reviewed",actor,decision=dict(zip(DIMENSIONS,values)),reason=body.reason)
    return {"revision":body.revision+1}

def quality_board(db,area="",month="",quarter=""):
    bounds=period(month,quarter,(0,time.time()+1))
    policy=weights("TRIVENI_CITIZEN_SCORE_WEIGHTS",CITIZEN)
    groups=defaultdict(list)
    # Multiple linked receipts from one account contribute one reviewed incident.
    sql="""SELECT w.alias,c.incident_id,c.location_id,max(q.reviewed) at,
            avg(q.usefulness) usefulness,avg(q.accuracy) accuracy,avg(q.assistance) assistance,avg(q.participation) participation
            FROM contribution_reviews q JOIN triage_cases c ON c.id=q.case_id AND c.incident_id=q.incident_id
            JOIN incident_work i ON i.incident_id=c.incident_id AND i.cycle=q.cycle AND i.status='verified'
            JOIN case_feedback f ON f.case_id=c.id AND f.incident_id=i.incident_id AND f.cycle=i.cycle AND f.outcome='confirmed'
            LEFT JOIN active_child_tickets t ON t.child=c.id JOIN citizen_wallet w ON w.case_id=coalesce(t.parent,c.id)
            WHERE q.reviewed>=? AND q.reviewed<? AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
            AND coalesce((SELECT state FROM verification_reviews v WHERE v.case_id=c.id AND v.state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1),'genuine')='genuine'
            GROUP BY w.alias,c.incident_id"""
    for r in db.execute(sql,bounds):
        if not area or district(r["location_id"])==area:groups[r["alias"]].append(r)
    result={}
    for alias,rows in groups.items():
        n=len(rows)
        breakdown={k:round(sum(r[k] for r in rows)*25/n,2) for k in DIMENSIONS}
        score=round(sum(breakdown[k]*policy[k]/100 for k in DIMENSIONS),1)
        level=next(label for cutoff,label in reversed(LEVELS) if score>=cutoff)
        result[alias]={"count":n,"breakdown":breakdown,"score":score,"level":level,"rank":None,
                       "next":next(({"score":cutoff,"label":label} for cutoff,label in LEVELS if cutoff>score),None)}
    qualified=sorted((v for v in result.values() if v["count"]>=MIN_REVIEWS),key=lambda v:-v["score"])
    for idx,item in enumerate(qualified):
        item["rank"]=qualified[idx-1]["rank"] if idx and item["score"]==qualified[idx-1]["score"] else idx+1
    return result,len(qualified),policy

def quality_profile(db,alias):
    board,total,policy=quality_board(db)
    own=board.get(alias,{"score":None,"rank":None,"count":0,"level":None,"next":None,"breakdown":{}})
    districts={r["district"] for r in ({"district":district(row[0])} for row in db.execute(
       """SELECT DISTINCT c.location_id FROM citizen_wallet w JOIN triage_cases c ON c.id=w.case_id WHERE w.alias=?""",(alias,))) if r["district"]}
    regions={}
    for name in districts:
        regional,n,_=quality_board(db,name)
        if alias in regional:regions[name]={"rank":regional[alias]["rank"],"eligible":n}
    reviews=[dict(r) for r in db.execute("""SELECT q.case_id,q.cycle,q.reviewed,q.reason,q.usefulness,q.accuracy,q.assistance,q.participation
        FROM contribution_reviews q JOIN triage_cases c ON c.id=q.case_id LEFT JOIN active_child_tickets t ON t.child=c.id
        JOIN citizen_wallet w ON w.case_id=coalesce(t.parent,c.id) WHERE w.alias=? ORDER BY q.reviewed DESC LIMIT 100""",(alias,))]
    return {**own,"reviews":reviews,"eligible":total,"minimum":MIN_REVIEWS,"weights":policy,"districts":regions}

@router.get("/citizen/rankings")
def rankings(district_filter:str="",basis:Literal["points","quality"]="points",month:str="",quarter:str="",authorization:str=Header(default="")):
    from .intelligence import locations
    scores=defaultdict(int)
    with connection() as db:
        areas=sorted({r["name"] for r in locations().values() if r["kind"]=="district"})
        if basis=="quality":
            board,total,policy=quality_board(db,district_filter,month,quarter)
            alias=citizen_alias(db,authorization) if authorization else None
            public=[]
            for p in db.execute("SELECT alias,preferences FROM citizen_preferences"):
                pref=json.loads(p["preferences"]);entry=board.get(p["alias"])
                if pref.get("public_ranking") and entry and entry["rank"]:
                    public.append({k:entry[k] for k in ("score","level","rank","count")}|{"name":pref["display_name"],"mine":p["alias"]==alias})
            return {"eligible":total,"minimum":MIN_REVIEWS,"rows":sorted(public,key=lambda r:(r["rank"],r["name"])),
                    "districts":areas,"mine":board.get(alias),"weights":policy}
        for r in qualified_credits(db):
            area=district(r["location_id"]) or "District unverified"
            if not district_filter or area==district_filter:scores[r["alias"]]+=r["points"]
        public=[]
        for r in db.execute("SELECT alias,preferences FROM citizen_preferences"):
            prefs=json.loads(r["preferences"]); alias=r["alias"]
            if prefs.get("public_ranking") and alias in scores:
                public.append({"name":prefs["display_name"],"points":scores[alias],
                               "rank":1+sum(v>scores[alias] for v in scores.values())})
        return {"eligible":len(scores),"rows":sorted(public,key=lambda v:(v["rank"],v["name"])),"districts":areas}
