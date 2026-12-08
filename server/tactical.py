"""Scoped tactical overlays. Positions are explicitly shared for five minutes."""
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit
from fastapi import APIRouter,Header,HTTPException
from pydantic import BaseModel,Field,ValidationError
from .cases import connection,staff,scoped,row_for,allowed,audit
from .governance import inbox
from .intelligence import locations
from .observations import pin
from .operations import Form

router=APIRouter(prefix="/api/officer")
class Point(Form):
    lat:float=Field(ge=-90,le=90)
    lon:float=Field(ge=-180,le=180)
    accuracy_m:float=Field(ge=0,le=100000)
class Resource(Point):
    name:str=Field(min_length=2,max_length=100)
    kind:str=Field(min_length=2,max_length=50)
    source:str=Field(max_length=400)
    location_id:str
    verified_until:int

def resources():
    filename=os.getenv("TRIVENI_RESOURCE_DIRECTORY")
    if not filename:return []
    try:
        rows=[Resource.model_validate(r) for r in json.loads(Path(filename).read_text(encoding="utf8"))]
        return [r.model_dump() for r in rows if r.verified_until>time.time() and r.location_id in locations()
                and urlsplit(r.source).scheme=="https"]
    except (OSError,ValueError,ValidationError,TypeError):
        return []

@router.get("/tactical")
def overlay(authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection() as db:
        groups=inbox(db,actor)
        points=[]
        for g in groups:
            for cid in g["cases"]:
                coords=pin(row_for(db,cid)["location_label"])
                if coords:
                    points.append(dict(**coords,id=g["incident_id"],case_id=cid,priority=g["priority"],district=g["district"]))
                    break
        ids={g["incident_id"] for g in groups}
        areas={g["location_id"] for g in groups}
        return dict(points=points,without_pin=len(groups)-len(points),resources=[r for r in resources() if r["location_id"] in areas],
            responders=[dict(r) for r in db.execute("SELECT * FROM responder_positions WHERE expires>? ",(time.time(),)) if r["incident_id"] in ids],
            satellite=os.getenv("TRIVENI_SATELLITE_TILE_URL","") or None,
            attribution=os.getenv("TRIVENI_SATELLITE_CREDIT",""),route=os.getenv("TRIVENI_MAP_ROUTE_URL","") or None)

@router.post("/cases/{cid}/position")
def position(cid:str,body:Point|None,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        row=scoped(actor,row_for(db,cid))
        db.execute("DELETE FROM responder_positions WHERE actor=? OR expires<=?",(actor,time.time()))
        if body:
            db.execute("INSERT INTO responder_positions VALUES(?,?,?,?,?,?)",(actor,row["incident_id"],body.lat,body.lon,body.accuracy_m,time.time()+300))
        audit(db,cid,"responder_position_shared" if body else "responder_position_withdrawn",actor,entity_type="incident",entity_id=row["incident_id"],
              decision="five_minute_consent" if body else "withdrawn")
        return {"shared":bool(body)}
