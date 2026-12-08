"""Human verification, citizen appeals, and quarterly inspection assignments."""

from datetime import datetime, timezone
import re
import time
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
from .cases import audit, connection, owner, profile, row_for, scoped, staff
from .governance import inbox
from .operations import Form, event, work
from .cases import allowed

def integrity_signals(text):
    signals=[]
    if len(re.findall(r"https?://",text,re.I))>=3 and re.search(r"buy|sale|promotion|discount|offer",text,re.I):
        signals.append("Repeated promotional links in report")
    coords=re.findall(r"GPS\s+(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)",text,re.I)
    if len(set(coords))>1:
        signals.append("Multiple reported positions need clarification")
    return signals


router=APIRouter(prefix="/api")
AUTH=Header(default="")
class ReviewedFault(Form):
    quote:str=Field(min_length=4,max_length=800)
    category:str=Field(max_length=40)
    department:str=Field(max_length=80)

class ReviewedSplit(Form):
    reason:str=Field(min_length=5,max_length=500)
    faults:list[ReviewedFault]=Field(min_length=2,max_length=6)

@router.post("/officer/cases/{cid}/reviewed-split")
def reviewed_split(cid:str,body:ReviewedSplit,authorization:str=AUTH):
    from .tickets import CIVIC,create_children,children
    from .intelligence import desks
    from .operations import work,members
    actor=staff(authorization,reviewer=True)
    with connection(True) as db:
        row=row_for(db,cid)
        if row["safety"]!="[]" or work(db,row["incident_id"])["status"] not in {"new","under_review","clarification_required"} or len(members(db,row["incident_id"]))!=1:
            raise HTTPException(409,"Split an independent civic receipt before assigning field work.")
        if db.execute("SELECT 1 FROM child_tickets WHERE parent=? OR child=?",(cid,cid)).fetchone():raise HTTPException(409,"Tickets already exist for this split.")
        parts={};routes={};ranges=[]
        for fault in body.faults:
            start=row["text"].find(fault.quote);end=start+len(fault.quote)
            if (start<0 or any(start<b and a<end for a,b in ranges) or fault.category not in CIVIC or
                fault.category in parts or fault.department not in desks(fault.category,row["location_id"])):
                raise HTTPException(422,"Choose distinct exact excerpts with eligible local civic departments.")
            ranges.append((start,end));parts[fault.category]=[fault.quote];routes[fault.category]=fault.department
        ref=event(db,cid,actor,"split_reviewed",body.reason)
        create_children(db,row,parts,actor,routes,f"event:{ref}")
        return {"children":children(db,cid,actor)}

class SplitCorrection(Form):
    withdraw:bool
    reason:str=Field(min_length=5,max_length=500)

@router.post("/officer/tickets/{cid}/split")
def correct_split(cid:str,body:SplitCorrection,authorization:str=AUTH):
    actor=staff(authorization,reviewer=True)
    with connection(True) as db:
        child=row_for(db,cid)
        t=db.execute("SELECT parent FROM child_tickets WHERE child=?",(cid,)).fetchone()
        if not t:raise HTTPException(422,"Select a child ticket.")
        if body.withdraw:
            if child["safety"]!="[]":raise HTTPException(409,"Review the reported danger before withdrawing this split.")
            db.execute("INSERT OR REPLACE INTO withdrawn_tickets VALUES(?,?)",(cid,body.reason))
        else:db.execute("DELETE FROM withdrawn_tickets WHERE child=?",(cid,))
        for key in (cid,t["parent"]):
            ref=event(db,key,actor,"split_corrected",body.reason)
            audit(db,key,"split_corrected",actor,decision={"child":cid,"withdrawn":body.withdraw},reason_ref=f"event:{ref}")
    return {"withdrawn":body.withdraw}

class Review(Form):
    state:Literal["needs_verification","genuine","confirmed_bogus","inconclusive","appealed"]
    reason:str=Field(min_length=5,max_length=500)
    previous:int=Field(ge=0)

def reviews(db,cid):
    return [dict(r) for r in db.execute("SELECT * FROM verification_reviews WHERE case_id=? ORDER BY id",(cid,))]

@router.post("/cases/{cid}/verification")
def review(cid:str,body:Review,authorization:str=AUTH,x_case_token:str=Header(default="")):
    with connection(True) as db:
        row=row_for(db,cid)
        if body.state=="appealed":
            owner(row,x_case_token)
            actor="citizen"
        else:
            actor=staff(authorization)
            scoped(actor,row)
            if body.state=="confirmed_bogus" and profile(actor) not in {"state_administrator","department_supervisor"}:
                raise HTTPException(403,"Supervisor review required.")
        existing=reviews(db,cid)
        if body.previous!=(existing[-1]["id"] if existing else 0):
            raise HTTPException(409,"Verification changed. Refresh the case.")
        if body.state=="appealed" and (not existing or existing[-1]["state"] not in {"needs_verification","confirmed_bogus","inconclusive"}):
            raise HTTPException(409,"There is no verification decision to appeal.")
        db.execute("INSERT INTO verification_reviews(case_id,at,actor,state,reason) VALUES(?,?,?,?,?)",
                   (cid,time.time(),actor,body.state,body.reason))
        ref=event(db,cid,actor,"verification_"+body.state,body.reason)
        audit(db,cid,"verification_review",actor,decision=body.state,reason_ref=f"event:{ref}")
        if body.state=="genuine":
            from .contributions import closed
            repair=work(db,row["incident_id"])
            if repair["status"]=="verified":closed(db,[row],repair["cycle"])
        return {"reviews":reviews(db,cid)}

def quarter_bounds(q):
    match=re.fullmatch(r"(20\d\d)-Q([1-4])",q)
    if not match:raise HTTPException(422,"Use YYYY-Q1 through YYYY-Q4.")
    year,quarter=map(int,match.groups())
    start=datetime(year,(quarter-1)*3+1,1,tzinfo=timezone.utc)
    end=datetime(year+(quarter==4),quarter*3%12+1,1,tzinfo=timezone.utc)
    return start.timestamp(),end.timestamp()

def clusters(db,actor,q):
    start,end=quarter_bounds(q)
    groups={}
    for r in inbox(db,actor):
        if start<=r["received"]<end and r["location_id"] and r["category"]:
            groups.setdefault((r["location_id"],r["category"]),[]).append(r)
    return [dict(area=items[0]["area"],category=cat,location_id=loc,incidents=len(items),case_id=items[0]["cases"][0],
                 evidence=[v["incident_id"] for v in items],department=items[0]["department"]) for (loc,cat),items in groups.items() if len(items)>1]

@router.get("/officer/inspections")
def inspections(quarter:str,authorization:str=AUTH):
    actor=staff(authorization)
    with connection() as db:
        recurring=clusters(db,actor,quarter)
        rows=inbox(db,actor)
        lo,hi=quarter_bounds(quarter)
        period=[r for r in rows if lo<=r["received"]<hi]
        visible={cid for r in rows for cid in r["cases"]}
        assignments=[dict(r) for r in db.execute("SELECT * FROM inspections WHERE quarter=? ORDER BY created DESC",(quarter,)) if r["case_id"] in visible]
        for a in assignments:
            point=next(r for r in rows if a["case_id"] in r["cases"])
            found=db.execute("SELECT max(at) FROM triage_log WHERE action='inspection_findings' AND json_extract(payload,'$.entity_id')=?",(a["id"],)).fetchone()[0]
            a["recurrence_after_findings"]=sum(r["received"]>found and r["category"]==point["category"] and r["location_id"]==point["location_id"] for r in rows) if found else None
        delays={}
        for r in period:
            if not r["overdue"] or not r["department"]:continue
            delays.setdefault(r["department"],[]).append(r["incident_id"])
        for group in recurring:
            related=[r for r in period if r["incident_id"] in group["evidence"]]
            group["reopened"]=sum(r["cycle"]>1 or r["status"]=="reopened" for r in related)
            group["hypothesis"]=("Check whether previously reported repairs have held." if group["reopened"] else
                                 "Inspect whether the separate faults share a service asset or maintenance schedule.")
        from .insights import metrics
        seasonal=metrics(db,rows)["seasonal_monthly_means"]
        return {"quarter":quarter,"review_delays":delays,"recurrence":recurring,"assignments":assignments,"period_incidents":len(period),
                "current_backlog":sum(r["status"] not in {"verified","rejected"} for r in period),
                "disputed_repairs":sum(bool(db.execute("SELECT 1 FROM case_feedback WHERE incident_id=? AND outcome='disputed'",(r["incident_id"],)).fetchone()) for r in period),
                "seasonal_monthly_means":seasonal}

@router.get("/officer/verification")
def verification_queue(authorization:str=AUTH):
    actor=staff(authorization)
    with connection() as db:
        queue=[]
        accessible=0
        matrix={"TP":0,"FP":0,"TN":0,"FN":0}
        for row in db.execute("SELECT * FROM triage_cases ORDER BY received DESC"):
            if not allowed(actor,row):continue
            accessible+=1
            signals=integrity_signals(row["text"])
            if db.execute("""SELECT 1 FROM image_fingerprints a JOIN image_fingerprints b ON a.digest=b.digest
                JOIN triage_cases c ON c.id=b.case_id WHERE a.case_id=? AND c.incident_id<>? LIMIT 1""",
                (row["id"],row["incident_id"])).fetchone():
                signals.append("Matching image on a different incident; verify its context")
            history=reviews(db,row["id"])
            state=history[-1]["state"] if history else "unverified"
            if state in {"genuine","confirmed_bogus"}:
                matrix[("TP" if signals else "FN") if state=="confirmed_bogus" else ("FP" if signals else "TN")]+=1
            if signals or history:
                queue.append({"id":row["id"],"signals":signals,"state":state,"safety":row["safety"]!="[]","history":history})
        tp,fp,tn,fn=(matrix[k] for k in ("TP","FP","TN","FN"))
        def ratio(n,d):return round(n/d,4) if d else None
        return {"queue":queue,"matrix":matrix,"rule_version":"integrity-v1","metrics":{
                "accuracy":ratio(tp+tn,tp+tn+fp+fn),"precision":ratio(tp,tp+fp),"recall":ratio(tp,tp+fn),
                "f1":ratio(2*tp,2*tp+fp+fn),"false_positive_rate":ratio(fp,fp+tn),"false_negative_rate":ratio(fn,fn+tp),
                "adjudicated_coverage":ratio(tp+fp+tn+fn,accessible),"awaiting_label_fraction":ratio(accessible-sum(matrix.values()),accessible)}}

class Assignment(Form):
    quarter:str
    case_id:str
    reason:str=Field(min_length=5,max_length=500)
class Finding(Form):
    revision:int=Field(ge=0)
    findings:str=Field(min_length=5,max_length=800)
    follow_up:str=Field(min_length=5,max_length=500)

@router.post("/officer/inspections")
def assign(body:Assignment,authorization:str=AUTH):
    actor=staff(authorization)
    if profile(actor) not in {"state_administrator","department_supervisor"}:raise HTTPException(403,"Supervisor approval required.")
    with connection(True) as db:
        item=next((r for r in clusters(db,actor,body.quarter) if body.case_id==r["case_id"]),None)
        if not item or not item["department"]:raise HTTPException(422,"Choose a scoped recurring issue with an accountable department.")
        old=db.execute("SELECT id FROM inspections WHERE quarter=? AND case_id=?",(body.quarter,body.case_id)).fetchone()
        if old:return {"id":old["id"]}
        iid="QC-"+uuid4().hex
        db.execute("""INSERT INTO inspections(id,case_id,quarter,department,state,reason,created)
            VALUES(?,?,?,?,'assigned',?,?)""",(iid,body.case_id,body.quarter,item["department"],body.reason,time.time()))
        ref=event(db,body.case_id,actor,"inspection_assigned",body.reason)
        audit(db,body.case_id,"inspection_assigned",actor,entity_id=iid,reason_ref=f"event:{ref}",evidence_refs=item["evidence"])
        return {"id":iid}

@router.post("/officer/inspections/{iid}")
def findings(iid:str,body:Finding,authorization:str=AUTH):
    actor=staff(authorization)
    with connection(True) as db:
        item=db.execute("SELECT * FROM inspections WHERE id=?",(iid,)).fetchone()
        if not item:raise HTTPException(404,"Inspection unavailable.")
        scoped(actor,row_for(db,item["case_id"]))
        if item["revision"]!=body.revision:raise HTTPException(409,"Refresh the inspection first.")
        db.execute("UPDATE inspections SET state='findings_recorded',findings=?,follow_up=?,revision=revision+1 WHERE id=?",
                   (body.findings,body.follow_up,iid))
        ref=event(db,item["case_id"],actor,"inspection_findings",body.findings+" · "+body.follow_up)
        audit(db,item["case_id"],"inspection_findings",actor,entity_id=iid,reason_ref=f"event:{ref}")
        return {"id":iid,"state":"findings_recorded"}
