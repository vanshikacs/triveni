"""Scoped incident inbox, state indicators, audit search and reviewed routing changes."""
import json
import time
import os
from collections import Counter, defaultdict
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query
from .cases import allowed, audit, connection, desk_areas, profile, staff
from .intelligence import ASSETS, desks, features, locations
from .model import settings
from .operations import DESKS, Form, work

router=APIRouter(prefix="/api")


@lru_cache(maxsize=50)
def district(location):
    if not location:
        return None
    node=locations().get(location,{})
    if node.get("kind")=="district":
        return node["name"]
    for parent in node.get("parents",[]):
        result=district(parent)
        if result:
            return result
    if node.get("kind")=="municipal_corporation":
        # The LGD urban export identifies the state. Resolve an exact, unique same-state
        # district label within this subset for map filtering.
        peers=[v for v in locations().values() if v["kind"]=="district" and v["name"]==node["name"]
               and set(v["parents"]) & set(node["parents"])]
        if len(peers)==1:return peers[0]["name"]
    return None


def inbox(db,actor,case_rows=None,work_by_id=None,*,individual=False):
    groups={}
    if case_rows is None:
        case_rows=db.execute("SELECT * FROM triage_cases ORDER BY received,id" if individual else
            """SELECT * FROM triage_cases WHERE id NOT IN (SELECT parent FROM active_child_tickets)
            AND id NOT IN (SELECT child FROM withdrawn_tickets) ORDER BY received,id""")
    for row in case_rows:
        if not allowed(actor,row):
            continue
        d=json.loads(row["current"] or "{}")
        iid=row["incident_id"]
        place=row["location_id"]
        key=row["id"] if individual else iid
        if key not in groups:
            desk=d.get("suggested_department")
            hours=DESKS.get(desk,{}).get("demo_first_review_hours")
            w=work(db,iid,work_by_id)
            due=row["received"]+hours*3600 if hours is not None else None
            groups[key]=dict(**w,department=desk,category=d.get("category"),priority=d.get("urgency") or "unknown",
               location_id=place,district=district(place),area=locations().get(place,{}).get("name"),
               received=row["received"],review_due=due,overdue=bool(due and (w["first_review"] or time.time())>due),
               cases=[],summary=d.get("summary") or row["text"][:180],fallback=(json.loads(row["run_info"] or "{}")).get("fallback"))
        g=groups[key]
        g["cases"].append(row["id"])
        if row["safety"]!="[]":
            g["priority"]="P1"
        elif d.get("urgency") and g["priority"]>d["urgency"]:
            g["priority"]=d["urgency"]
    return sorted(groups.values(),key=lambda g:(g["priority"],not g["overdue"],-g["received"]))


@router.get("/officer/incidents")
def incidents(authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        rows=inbox(db,actor,individual=profile(actor)=="central_grievance_officer")
        checks=dict(db.execute("SELECT case_id,state FROM verification_reviews ORDER BY id"))
        messages=dict(db.execute("SELECT case_id,count(*) FROM case_events WHERE kind IN ('department_update','staff_message','message','clarification_requested') GROUP BY case_id"))
        for item in rows:
            item["pending_verification"]=item["status"] not in {"verified","rejected","intake_verified"} and any(checks.get(cid)!="genuine" for cid in item["cases"])
            item["department_messages"]=sum(messages.get(cid,0) for cid in item["cases"])
        return rows


@router.get("/recognition")
def district_recognition():
    with connection() as db:
        counts=Counter(district(r[0]) or "District unverified" for r in db.execute(
            "SELECT location_id FROM triage_cases JOIN eligible_case_recognition ON id=case_id WHERE public=1"))
        return dict(counts)


@router.get("/state")
def state(authorization:str=Header(default="")):
    staff(authorization,reviewer=True)
    with connection() as db:
        groups=inbox(db,"reviewer")
        geo,areas,priority,backlog,repeat,performance=Counter(),Counter(),Counter(),Counter(),Counter(),{}
        repair_hours=int(os.getenv("TRIVENI_DEMO_REPAIR_HOURS") or 72)
        for g in groups:
            desk=g["department"] or "Unrouted"
            geo[g["district"] or "District unverified"]+=1
            areas[g["area"] or "Area unverified"]+=1
            priority[g["priority"]]+=1
            if g["status"]!="verified":
                backlog[desk]+=1
            if g["location_id"] and g["category"]:
                repeat[(g["area"],g["category"])]+=1
            stats=performance.setdefault(desk,dict(incidents=0,verified=0,reopened=0,reviewed=0,
                           verified_routine_repairs=0,on_time_routine_repairs=0,on_time_reviews=0,review_hours_total=0,
                           ratings=[],ratings_received=0,completed_with_evidence=0))
            stats["incidents"]+=1
            stats["verified"]+=g["status"]=="verified"
            stats["reopened"]+=bool(db.execute("""SELECT 1 FROM triage_log WHERE action='complaint_reopened'
               AND json_extract(payload,'$.entity_id')=? UNION ALL
               SELECT 1 FROM case_feedback WHERE incident_id=? AND outcome='disputed' LIMIT 1""",
               (g["incident_id"],g["incident_id"])).fetchone())
            stats["completed_with_evidence"]+=g["cycle"]>0
            if g["status"]=="verified" and g["priority"]!="P1":
                proof=db.execute("SELECT max(at) FROM case_evidence WHERE incident_id=? AND cycle=?",(g["incident_id"],g["cycle"])).fetchone()[0]
                if proof:
                    # Measure the submitted repair time, not the upload or citizen response time.
                    finished=db.execute("""SELECT max(at) FROM triage_log WHERE action='resolution_submitted'
                         AND json_extract(payload,'$.entity_id')=?""",(g["incident_id"],)).fetchone()[0]
                    if finished:
                        stats["verified_routine_repairs"]+=1
                        stats["on_time_routine_repairs"]+=finished<=g["received"]+repair_hours*3600
            if g["first_review"] and g["review_due"]:
                stats["reviewed"]+=1
                stats["review_hours_total"]+=(g["first_review"]-g["received"])/3600
                stats["on_time_reviews"]+=g["first_review"]<=g["review_due"]
            ratings=db.execute("SELECT count(*),avg(rating) FROM case_feedback WHERE incident_id=?",(g["incident_id"],)).fetchone()
            stats["ratings_received"]+=ratings[0]
            if ratings[0]:
                stats["ratings"].append(ratings[1])
        for v in performance.values():
            ratings=v.pop("ratings")
            v["mean_rating"]=round(sum(ratings)/len(ratings),2) if ratings else None
            hours=v.pop("review_hours_total")
            v["mean_first_review_hours"]=round(hours/v["reviewed"],2) if v["reviewed"] else None
            # No official repair deadline. Quality score shown only when verified and rated evidence exists.
            v["demo_quality_score"]=round(100*(v["mean_rating"]/5+v["verified"]/v["incidents"]+
                      (1-v["reopened"]/v["incidents"]))/3) if ratings and v["completed_with_evidence"] else None
        scores=sorted([v["demo_quality_score"] for name,v in performance.items() if name in DESKS and v["demo_quality_score"] is not None],reverse=True)
        for name,v in performance.items():
            score=v["demo_quality_score"]
            v["demo_rank"]=scores.index(score)+1 if name in DESKS and score is not None else None
        changed=defaultdict(Counter)
        for r in db.execute("""SELECT payload, json_extract(original,'$.language') lang FROM triage_log
                      JOIN triage_cases ON triage_cases.id=triage_log.case_id WHERE action='officer_decision'"""):
            rec=json.loads(r["payload"])
            for key in ["category","suggested_department","incident_id"]:
                before,after=rec["previous"].get(key),rec["decision"].get(key)
                if before!=after:
                    label="association changed" if key=="incident_id" else f"{before} → {after}"
                    changed[key][label]+=1
            if rec["previous"].get("category")!=rec["decision"].get("category"):
                changed["language"][r["lang"] or "unknown"]+=1
        total=db.execute("SELECT count(*) FROM triage_cases WHERE id NOT IN (SELECT child FROM child_tickets)").fetchone()[0]
        verified=sum(g["status"]=="verified" for g in groups)
        counts=db.execute("""SELECT sum(json_extract(current,'$.suggested_department') IS NULL),
                  sum(stage IN ('fallback_review','urgent_review','manual_review')) FROM triage_cases""").fetchone()
        return dict(complaints=total,incidents=len(groups),verified=verified,pending=len(groups)-verified,
               overdue=sum(g["overdue"] and not g["first_review"] for g in groups),
               abstentions=counts[0] or 0,awaiting_review=counts[1] or 0,backlog=backlog,
               geography=geo,jurisdictions=areas,demo_repair_hours=repair_hours,priority=priority,performance=performance,corrections=changed,
               recurring=[dict(area=k[0],category=k[1],incidents=v) for k,v in repeat.items() if v>1],
               health={"database":"available","llm":"configured" if settings()[1] else "rules fallback",
                       "relay":"manual text and interpretation","dispatch":"112 phone link"})


@router.get("/officer/audit")
def explorer(q:str=Query("",max_length=90),actor_filter:str=Query("",max_length=80),entity:str=Query("",max_length=90),
             since:float=0,until:float=1e12,before_seq:int=2**62,authorization:str=Header(default="")):
    actor=staff(authorization)
    scope=actor.split("/")[1] if actor.startswith("desk/") and profile(actor)!="district_administrator" else None
    areas=desk_areas(actor)
    area_json=json.dumps(areas) if areas is not None else None
    with connection() as db:
        rows=db.execute("""SELECT l.* FROM triage_log l JOIN triage_cases c ON c.id=l.case_id
             WHERE (? IS NULL OR json_extract(c.current,'$.suggested_department')=?)
             AND (? IS NULL OR c.location_id IN (SELECT value FROM json_each(?)))
             AND l.at BETWEEN ? AND ? AND l.seq<? AND instr(l.actor,?)>0
             AND (instr(COALESCE(json_extract(payload,'$.entity_id'),l.case_id),?)>0 OR instr(COALESCE(json_extract(payload,'$.entity_type'),'case'),?)>0)
             AND (instr(l.action,?)>0 OR instr(l.case_id,?)>0 OR instr(l.payload,?)>0)
             ORDER BY l.seq DESC LIMIT 200""",(scope,scope,area_json,area_json,since,until,before_seq,actor_filter,entity,entity,q,q,q))
        return [{**dict(r),"payload":json.loads(r["payload"])} for r in rows]


def active_example(db,seq):
    return db.execute("""SELECT x.value,l.case_id,l.payload FROM triage_examples x JOIN triage_log l ON l.seq=x.decision_seq
       WHERE x.decision_seq=? AND NOT EXISTS (SELECT 1 FROM triage_log n WHERE n.case_id=l.case_id
       AND n.action='officer_decision' AND n.seq>l.seq)""",(seq,)).fetchone()


class RuleAction(Form):
    action: Literal["propose","activate","retire"]


@router.get("/officer/routing-changes")
def changes(authorization:str=Header(default="")):
    staff(authorization,reviewer=True)
    with connection() as db:
        return [dict(r) for r in db.execute("SELECT * FROM routing_changes ORDER BY version DESC")]


@router.post("/officer/routing-changes/{seq}")
def change(seq:int,body:RuleAction,authorization:str=Header(default="")):
    actor=staff(authorization,reviewer=True)
    with connection(True) as db:
        row=active_example(db,seq)
        if not row:
            raise HTTPException(409,"A current, separately reviewed example is required.")
        ex=json.loads(row["value"])
        decision=json.loads(row["payload"])
        if not ex["assets"] or decision["previous"].get("urgency")=="P1" or decision["decision"].get("urgency")=="P1":
            raise HTTPException(422,"Routing changes require a routine case with a known asset.")
        current=db.execute("SELECT * FROM routing_changes WHERE example_seq=?",(seq,)).fetchone()
        if body.action=="propose" and not current:
            db.execute("INSERT INTO routing_changes(example_seq,status,proposed_by,created) VALUES(?,'proposed',?,?)",(seq,actor,time.time()))
        elif current and (current["status"],body.action) in {("proposed","activate"),("active","retire")}:
            db.execute("UPDATE routing_changes SET status=?,approved_by=? WHERE example_seq=?",
                       ("active" if body.action=="activate" else "retired",actor,seq))
        else:
            raise HTTPException(409,"Routing change has moved to another stage.")
        result=dict(db.execute("SELECT * FROM routing_changes WHERE example_seq=?",(seq,)).fetchone())
        audit(db,row["case_id"],"routing_change_"+body.action,actor,entity_type="routing_rule",entity_id=str(result["version"]),
              previous=dict(current) if current else None,decision=result)
        return result


def reviewed_route(db,row,d):
    if d.urgency=="P1" or d.emergency_indicators or not row["location_id"] or row["safety"]!="[]":
        return None
    asset=features(row["text"],ASSETS)
    matches=[]
    for rule in db.execute("SELECT version,example_seq FROM routing_changes WHERE status='active' ORDER BY version DESC"):
        rec=active_example(db,rule["example_seq"])
        if not rec:
            continue
        ex=json.loads(rec["value"])
        prev=json.loads(rec["payload"])["previous"]
        if (ex["location_id"]==row["location_id"] and prev.get("category")==d.category and set(ex["assets"])==asset
            and ex["department"] in desks(ex["category"],row["location_id"])):
            matches.append({**ex,"version":rule["version"]})
    return matches[0] if matches and len({(m["category"],m["department"]) for m in matches})==1 else None
