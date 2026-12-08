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
        integrity=db.execute("SELECT state FROM verification_reviews WHERE case_id=? ORDER BY id DESC LIMIT 1",(row["id"],)).fetchone()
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
          AND coalesce((SELECT v.state FROM verification_reviews v WHERE v.case_id=c.id ORDER BY id DESC LIMIT 1),'genuine')='genuine'
          GROUP BY w.alias,c.incident_id,x.kind ORDER BY at DESC""")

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
            if r["alias"]==alias:history.append({k:r[k] for k in ("kind","points","at","case_id","incident_id")}|{"district":area})
        def rank(group):
            return {"rank":1+sum(v>group[alias] for v in group.values()) if alias in group else None,"eligible":len(group)}
        n=len({r["incident_id"] for r in history})
        return {"points":state.get(alias,0),"verified_reports":len({r["incident_id"] for r in history if r["kind"]=="verified_report"}),"contributions":len(history),"resolved_incidents":n,"history":history,
                "state":rank(state),"districts":{k:rank(g) for k,g in regions.items() if alias in g},
                "badges":(["Verified contributor"] if n else [])+(["Community contributor"] if n>=5 else []),
                "policy":{k:points(k) for k in DEFAULT_POINTS}}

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

@router.get("/citizen/rankings")
def rankings(district_filter:str=""):
    from .intelligence import locations
    scores=defaultdict(int)
    with connection() as db:
        areas=sorted({r["name"] for r in locations().values() if r["kind"]=="district"})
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
