"""Public civic scorecards use comparable LGD areas and suppress small cohorts."""
from collections import defaultdict

from statistics import mean, median
import time
from fastapi import APIRouter, HTTPException
from .cases import connection
from .governance import inbox
from .intelligence import locations
from .score_policy import DEPARTMENT,weights,period

router=APIRouter(prefix="/api")
MINIMUM=5
CIVIC={"water","power","streetlight","sanitation","road","municipal","education","anganwadi"}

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
    now=time.time()
    bounds=period(month,quarter,(now-90*86400,now))
    policy=weights("TRIVENI_DEPARTMENT_SCORE_WEIGHTS",DEPARTMENT)
    groups=defaultdict(list)
    with connection() as db:
        for r in inbox(db,"reviewer"):
            if not bounds[0]<=r["received"]<bounds[1] or r["priority"]=="P1" or r["category"] not in CIVIC:continue
            if not r["location_id"] or not r["department"] or category and category!=r["category"]:continue
            chain=ancestors(r["location_id"])
            if district and district not in chain:continue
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
            kind=locations()[loc]["kind"]
            first_half=[r for r in rows if r["received"]<(bounds[0]+bounds[1])/2]
            second_half=[r for r in rows if r["received"]>=(bounds[0]+bounds[1])/2]
            trend=None
            if min(len(first_half),len(second_half))>=MINIMUM:
                trend=round(100*(sum(r["status"]=="verified" for r in second_half)/len(second_half)-
                                 sum(r["status"]=="verified" for r in first_half)/len(first_half)),1)
            sla=reviewed/due if due>=MINIMUM else None
            published.append(dict(_times=times,_covered=covered,_sustained=sustained,_sla=sla,_rating=mean(ratings) if len(ratings)>=MINIMUM else None,area_kind=kind,verified=closed,trend_pp=trend,location_id=loc,district=rows[0]["district"],area=locations()[loc]["name"],department=desk,category=cat,severity=severity,complexity=complexity,volume=n,
                median_resolution_hours=round(median(times),2) if len(times)>=MINIMUM else None,
                sla_percent=round(100*sla) if sla is not None else None,
                sustained_repair_percent=round(100*sustained/covered) if covered>=MINIMUM else None,
                satisfaction=round(mean(ratings),2) if len(ratings)>=MINIMUM else None,
                workload_band="5–9" if n<10 else "10–24" if n<25 else "25–49" if n<50 else "50+",reopened=reopens,repeat_incidents=sum(max(0,r["cycle"]-1) for r in rows),backlog=sum(r["status"] not in {"verified","rejected"} for r in rows),
                timely_updates_percent=round(100*timely/due) if due>=MINIMUM else None,score=None))
        def cohort(r):
            return (r["district"] or r["location_id"],r["category"],r["severity"],r["complexity"],r["area_kind"],r["workload_band"])
        cohorts=defaultdict(list)
        for item in published:cohorts[cohort(item)].append(item)
        for peers in cohorts.values():
            durations=[t for r in peers for t in r["_times"]]
            benchmark=max(1,median(durations)) if len(durations)>=MINIMUM else None
            for r in peers:
                covered=r["_covered"];r["benchmark_hours"]=round(benchmark,2) if benchmark is not None else None
                components={"quality":100*r["_sustained"]/covered if covered>=MINIMUM else None,
                    "sla":100*r["_sla"] if r["_sla"] is not None else None,
                    "efficiency":100*sum(t<=benchmark for t in r["_times"])/covered if benchmark is not None and covered>=MINIMUM else None,
                    "feedback":20*r["_rating"] if r["_rating"] is not None else None,"recurrence":100*(1-r["reopened"]/r["volume"])}
                r["breakdown"]={k:round(v,1) if v is not None else None for k,v in components.items()}
                if r["verified"]>=MINIMUM and all(v is not None for v in components.values()):
                    r["score"]=round(sum(policy[k]*v/100 for k,v in components.items()),1)
                for k in ("_times","_covered","_sustained","_sla","_rating"):del r[k]
            scored=[r["score"] for r in peers if r["score"] is not None]
            for r in peers:
                r["rank"]=1+sum(v>r["score"] for v in scored) if r["score"] is not None and len(scored)>1 else None
        published=[r for r in published if all(not key or key in ancestors(r["location_id"]) for key in (administration,area))]
        return {"minimum_sample":MINIMUM,"weights":policy,"groups":sorted(published,key=lambda r:(cohort(r),r["rank"] or 100000,r["area"])),
                "areas":[{"id":k,"name":v["name"],"kind":v["kind"]} for k,v in locations().items()]}
