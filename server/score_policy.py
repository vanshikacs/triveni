"""Demonstration scoring weights and UTC reporting periods shared by both leaderboards."""
import json
import math
import os
from datetime import datetime,timezone
from fastapi import HTTPException
from .oversight import quarter_bounds

CITIZEN={"usefulness":40,"accuracy":25,"assistance":20,"participation":15}
DEPARTMENT={"quality":30,"sla":25,"efficiency":20,"feedback":15,"recurrence":10}

def weights(name,defaults):
    raw=os.getenv(name)
    if not raw:return defaults
    try:
        values=json.loads(raw)
        if (set(values)==set(defaults) and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=100 for v in values.values())
                and abs(sum(values.values())-100)<1e-6):return values
    except (TypeError,ValueError,AttributeError):pass
    raise HTTPException(503,"Scoring policy configuration is invalid.")

def period(month,quarter,default):
    if month and quarter:raise HTTPException(422,"Choose a month or quarter.")
    if quarter:return quarter_bounds(quarter)
    if not month:return default
    try:
        start=datetime.strptime(month,"%Y-%m").replace(tzinfo=timezone.utc)
        end=start.replace(year=start.year+int(start.month==12),month=start.month%12+1)
    except (ValueError,OverflowError):raise HTTPException(422,"Use YYYY-MM.")
    return start.timestamp(),end.timestamp()
