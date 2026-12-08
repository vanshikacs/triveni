"""Public civic scorecards use comparable LGD areas and suppress small cohorts."""
from collections import defaultdict
from datetime import datetime, timezone
from statistics import mean, median
import time
from fastapi import APIRouter, HTTPException
from .cases import connection
from .governance import inbox
from .intelligence import locations
from .oversight import quarter_bounds

router=APIRouter(prefix="/api")
MINIMUM=5
CIVIC={"water","power","streetlight","sanitation","road","municipal","school","anganwadi"}

def ancestors(key):
    result=set()
    pending=[key]
    while pending:
        current=pending.pop()
        if current in result:continue
        result.add(current)
        pending.extend(locations().get(current,{}).get("parents",[]))
    return result

@router.get("/performance")
def scorecards(category:str="",district:str="",administration:str="",area:str="",month:str="",quarter:str=""):
    if month and quarter:raise HTTPException(422,"Choose a month or a quarter.")
    if month:
        try:
            start=datetime.strptime(month,"%Y-%m").replace(tzinfo=timezone.utc)
            end=start.replace(year=start.year+int(start.month==12),month=start.month%12+1)
        except ValueError:raise HTTPException(422,"Use YYYY-MM.")
        bounds=start.timestamp(),end.timestamp()
    else:bounds=quarter_bounds(quarter) if quarter else (time.time()-90*86400,time.time())
    groups=defaultdict(list)
    with connection() as db:
        for r in inbox(db,"reviewer"):
            if not bounds[0]<=r["received"]<bounds[1] or r["priority"]=="P1" or r["category"] not in CIVIC:continue
            if not r["location_id"] or not r["department"] or category and category!=r["category"]:continue
            chain=ancestors(r["location_id"])
            if any(k and k not in chain for k in (district,administration,area)):continue
            complexity="coordinated" if len(r["cases"])>1 or db.execute("SELECT 1 FROM child_tickets WHERE child=?",(r["cases"][0],)).fetchone() else "single"
            groups[(r["location_id"],r["department"],r["category"],r["priority"],complexity)].append(r)
        published=[]
        for (loc,desk,cat,severity,complexity),rows in groups.items():
            n=len(rows)
            if n<MINIMUM:continue
            times=[];ratings=[];sustained=0;reviewed=0;timely=0;reopens=0;due=0;closed=0;covered=0
            for r in rows:
                iid=r["incident_id"];cid=r["cases"][0]
                votes=db.execute("SELECT avg(rating) FROM case_feedback WHERE incident_id=?",(iid,)).fetchone()[0]
                if votes is not None:ratings.append(votes)
                reopened=db.execute("SELECT 1 FROM case_events WHERE case_id=? AND kind IN ('complaint_reopened','incident_reopened') LIMIT 1",(cid,)).fetchone()
                reopens+=bool(reopened or r["cycle"]>1)
                if r["review_due"] and (r["first_review"] or r["review_due"]<=time.time()):
                    due+=1;reviewed+=bool(r["first_review"] and r["first_review"]<=r["review_due"])
                    first=db.execute("SELECT min(at) FROM case_events WHERE case_id=? AND kind IN ('department_update','status_updated','assignment_accepted','resolution_submitted','clarification_requested','staff_message')",(cid,)).fetchone()[0]
                    timely+=bool(first and first<=r["review_due"])
                if r["status"]=="verified":
                    closed+=1;sustained+=not reopened and r["cycle"]==1
                    at=db.execute("SELECT max(at) FROM case_events WHERE case_id=? AND kind='incident_verified'",(cid,)).fetchone()[0]
                    if at:times.append(max(0,at-r["received"])/3600)
                if r["cycle"]>0:covered+=1
            sla=reviewed/due if due>=MINIMUM else None
            score=round(100*(.30*sla+.35*sustained/covered+.25*mean(ratings)/5+.10*(1-reopens/n)),1) if sla is not None and covered>=MINIMUM and len(ratings)>=MINIMUM else None
            published.append(dict(location_id=loc,district=rows[0]["district"],area=locations()[loc]["name"],department=desk,category=cat,severity=severity,complexity=complexity,volume=n,
                median_resolution_hours=round(median(times),2) if len(times)>=MINIMUM else None,
                sla_percent=round(100*sla) if sla is not None else None,
                sustained_repair_percent=round(100*sustained/covered) if covered>=MINIMUM else None,
                satisfaction=round(mean(ratings),2) if len(ratings)>=MINIMUM else None,
                workload_band="5–9" if n<10 else "10–24" if n<25 else "25–49" if n<50 else "50+",reopened=reopens,repeat_incidents=sum(max(0,r["cycle"]-1) for r in rows),backlog=sum(r["status"] not in {"verified","rejected"} for r in rows),
                timely_updates_percent=round(100*timely/due) if due>=MINIMUM else None,score=score))
        for r in published:
            peers=[v["score"] for v in published if (v["category"],v["severity"],v["complexity"],v["workload_band"])==(r["category"],r["severity"],r["complexity"],r["workload_band"]) and v["score"] is not None]
            r["rank"]=1+sum(v>r["score"] for v in peers) if r["score"] is not None and len(peers)>1 else None
        return {"minimum_sample":MINIMUM,"groups":published,"areas":[{"id":k,"name":v["name"],"kind":v["kind"]} for k,v in locations().items()]}
