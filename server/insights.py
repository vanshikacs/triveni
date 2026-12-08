"""Scoped governance measurements and privacy-limited public accountability."""
from collections import Counter,defaultdict
import csv
from datetime import date,datetime,timezone,timedelta
import io
import json
from typing import Literal
from statistics import mean,median,pstdev
import time
from fastapi import APIRouter,Header,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,ConfigDict,Field
from .interpretation import structured
from .cases import audit,connection,staff,row_for,scoped
from .governance import inbox
from .intelligence import locations

router=APIRouter(prefix="/api")

class Selection(BaseModel):
    kind:Literal["audit","incidents"]
    ids:list[str]=Field(min_length=1,max_length=500)


@router.post("/officer/export")
def selected_export(body:Selection,authorization:str=Header(default="")):
    actor=staff(authorization)
    out=[]
    with connection(True) as db:
        cases={}
        if body.kind=="audit":
            for key in dict.fromkeys(body.ids):
                row=db.execute("SELECT * FROM triage_log WHERE seq=?",(key,)).fetchone()
                if not row:raise HTTPException(404,"Export selection unavailable.")
                case=scoped(actor,row_for(db,row["case_id"]))
                fields=json.loads(row["payload"])
                out.append({k:row[k] for k in ("seq","case_id","at","actor","action")}|
                           {"entity_type":fields.get("entity_type"),"evidence_refs":fields.get("evidence_refs",[])})
                cases[case["id"]]=case["incident_id"]
        else:
            items={r["incident_id"]:r for r in inbox(db,actor)}
            for key in dict.fromkeys(body.ids):
                if key not in items:raise HTTPException(404,"Export selection unavailable.")
                r=items[key]
                out.append({k:r[k] for k in ("incident_id","district","category","department","status","priority","received")}
                           | {"location":row_for(db,r["cases"][0])["location_label"] or r["area"]})
                cases[r["cases"][0]]=key
        for cid,iid in cases.items():
            audit(db,cid,"summary_exported",actor,entity_type="incident",entity_id=iid,decision=body.kind)
    return out

def selected(db,actor,start,end,category,region,desk,status):
    if start and end and end<start:
        raise HTTPException(422,"The end date must follow the start date.")
    return [r for r in inbox(db,actor) if (not category or r["category"]==category) and (not region or r["district"]==region)
            and (not desk or r["department"]==desk) and (not status or r["status"]==status)
            and (not start or datetime.fromtimestamp(r["received"],timezone.utc).date()>=start)
            and (not end or datetime.fromtimestamp(r["received"],timezone.utc).date()<=end)]


def metrics(db,rows):
    months=defaultdict(lambda:{"incidents":0,"emergencies":0})
    by_area=Counter()
    geo=Counter()
    category=Counter()
    durations=[]
    for r in rows:
        month=datetime.fromtimestamp(r["received"],timezone.utc).strftime("%Y-%m")
        months[month]["incidents"]+=1
        months[month]["emergencies"]+=r["priority"]=="P1"
        kind=locations().get(r["location_id"],{}).get("kind")
        geo["rural" if kind in {"village","gram_panchayat"} else "urban" if kind=="municipal_corporation" else "unverified"]+=1
        category[r["category"] or "unknown"]+=1
        if r["location_id"]:
            by_area[(r["area"],r["category"])]+=1
        if r["status"]=="verified":
            last=db.execute("""SELECT max(at) FROM triage_log WHERE action='status_updated'
                AND json_extract(payload,'$.entity_id')=? AND json_extract(payload,'$.decision')='verified'""",(r["incident_id"],)).fetchone()[0]
            if last:
                durations.append(max(0,last-r["received"])/3600)
    today=datetime.now(timezone.utc).date()
    weekly=[sum(today-timedelta(days=7*(i+1))<=datetime.fromtimestamp(r["received"],timezone.utc).date()<today-timedelta(days=7*i)
                for r in rows) for i in range(8)]
    coverage=max((time.time()-r["received"] for r in rows),default=0)/86400
    forecast=None
    if coverage>=56 and sum(weekly)>=20 and sum(n>0 for n in weekly)>=6:
        forecast={"weekly_mean":round(mean(weekly),1),"weekly_sd":round(pstdev(weekly),1),"weeks":list(reversed(weekly))}
    seasonal=defaultdict(list)
    for month,counts in months.items():
        if month!=today.strftime("%Y-%m"):
            seasonal[month[-2:]].append(counts["incidents"])
    seasonal_means={k:round(mean(v),1) for k,v in sorted(seasonal.items())} if len(seasonal)==12 and min(map(len,seasonal.values()))>=2 else {}
    return {"incidents":len(rows),"cases":sum(len(r["cases"]) for r in rows),"categories":category,
            "months":dict(sorted(months.items())),"geographic_coverage":geo,"resolved":sum(r["status"]=="verified" for r in rows),
            "resolution_hours_median":round(median(durations),2) if durations else None,
            "resolution_hours_mean":round(mean(durations),2) if durations else None,"resolution_sample":len(durations),
            "linked_cases_above_one":sum(len(r["cases"])-1 for r in rows),
            "recurrence":[{"area":k[0],"category":k[1],"incidents":v} for k,v in by_area.most_common() if v>=2],
            "forecast":forecast,"seasonal_monthly_means":seasonal_means}


class Plan(BaseModel):
    model_config=ConfigDict(extra="forbid")
    priorities:list[int]=Field(min_length=1,max_length=5)


@router.post("/officer/planning")
async def planning(start:date|None=None,end:date|None=None,category:str="",region:str="",desk:str="",status:str="",authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        rows=selected(db,actor,start,end,category,region,desk,status)
        measures=metrics(db,rows)
    options=[f"Review preventive maintenance for {r['category']} in {r['area']} ({r['incidents']} separate incidents)."
             for r in measures["recurrence"][:4]]
    overdue=sum(r["overdue"] and not r["first_review"] for r in rows)
    if overdue:options.append(f"Assign first-review capacity for {overdue} overdue incidents.")
    if not options:return {"source":"stored counts","recommendations":[]}
    # The provider can select/order grounded options, never manufacture a statistic or case.
    started=time.monotonic()
    source="aggregate rules"
    selected_options=options
    model=cost=None
    try:
        proposed=await structured(dict(enumerate(options)),"Order relevant planning options. Return JSON priorities as indices from the supplied list.",Plan,"rank_options")
        if any(i not in range(len(options)) for i in proposed["priorities"]):raise ValueError()
        selected_options=[options[i] for i in dict.fromkeys(proposed["priorities"])]
        source,model,cost="model-ranked stored counts",proposed["model"],proposed["estimated_cost_usd"]
    except (HTTPException,ValueError):
        pass
    with connection(True) as db:
        audit(db,rows[0]["cases"][0],"planning_summary",actor,decision=source,model_version=model,
              latency_ms=round((time.monotonic()-started)*1000),estimated_cost_usd=cost)
    return {"source":source,"recommendations":selected_options}


@router.get("/officer/insights")
def insights(start:date|None=None,end:date|None=None,category:str="",region:str="",desk:str="",status:str="",authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        rows=selected(db,actor,start,end,category,region,desk,status)
        return {**metrics(db,rows),"register":[{k:r[k] for k in ("incident_id","cases","area","category","department","status","priority")} for r in rows]}

@router.get("/officer/reports.csv")
def export(start:date|None=None,end:date|None=None,category:str="",region:str="",desk:str="",status:str="",authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        rows=selected(db,actor,start,end,category,region,desk,status)
        buffer=io.StringIO(newline="")
        writer=csv.writer(buffer)
        writer.writerow(["incident_id","district","department","category","status","priority","case_count","received_utc"])
        for r in rows:
            writer.writerow([r["incident_id"],r["district"],r["department"],r["category"],r["status"],r["priority"],len(r["cases"]),
                             datetime.fromtimestamp(r["received"],timezone.utc).isoformat()])
            audit(db,r["cases"][0],"incident_exported",actor,entity_type="incident",entity_id=r["incident_id"],
                  decision="summary_csv",reason="Authorized filtered report export.")
    return Response(buffer.getvalue(),media_type="text/csv",headers={"Content-Disposition":'attachment; filename="triveni-incidents.csv"'})

@router.get("/impact")
def impact():
    with connection() as db:
        rows=[r for r in inbox(db,"reviewer") if r["priority"]!="P1" and r["category"] in
              {"water","power","streetlight","sanitation","road","municipal"}]
        groups=defaultdict(list)
        horizon=time.time()-90*86400
        for r in rows:
            if r["received"]>=horizon and r["district"] and r["department"]:
                for region in (r["district"],"Uttar Pradesh"):
                    groups[(region,r["department"],r["category"])].append(r)
        scores=[]
        for (district,dept,category),items in groups.items():
            if len(items)<5:continue
            n=len(items)
            verified=sum(r["status"]=="verified" for r in items)
            ontime=sum(bool(r["first_review"] and r["review_due"] and r["first_review"]<=r["review_due"]) for r in items)
            ratings=[]
            reopened=0
            for r in items:
                feedback=db.execute("SELECT avg(rating),max(outcome='disputed') FROM case_feedback WHERE incident_id=?",(r["incident_id"],)).fetchone()
                if feedback[0] is not None:ratings.append(feedback[0])
                reopened+=bool(feedback[1])
            score=round(100*(.3*ontime/n+.35*verified/n+.25*mean(ratings)/5+.1*(1-reopened/n)),1) if len(ratings)>=5 else None
            scores.append(dict(district=district,department=dept,category=category,sample=n,verified=verified,reviewed_in_target=ontime,
                feedback_sample=len(ratings),disputed=reopened,score=score,p2=sum(r["priority"]=="P2" for r in items)))
        for item in scores:
            peers=[r["score"] for r in scores if r["category"]==item["category"] and r["district"]==item["district"] and r["score"] is not None]
            item["rank"]=1+sum(v>item["score"] for v in peers) if item["score"] is not None and len(peers)>1 else None
        monthly=db.execute("""SELECT strftime('%Y-%m',approved,'unixepoch') month,count(*) n FROM eligible_case_recognition
                               WHERE public=1 GROUP BY month ORDER BY month DESC LIMIT 12""").fetchall()
        return {"civic_incidents":len(rows),"verified_repairs":sum(r["status"]=="verified" for r in rows),
                "scorecards":scores,"minimum_sample":5,"monthly_contributions":[dict(r) for r in monthly],
                "consented_contributions":db.execute("SELECT count(*) FROM eligible_case_recognition WHERE public=1").fetchone()[0]}
