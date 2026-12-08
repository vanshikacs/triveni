"""Scoped tactical overlays. Positions are explicitly shared for five minutes."""
import json
import math
import httpx
import os
from pathlib import Path
import time
from urllib.parse import urlsplit
from fastapi import APIRouter,Header,HTTPException
from pydantic import BaseModel,Field,ValidationError
from .cases import connection,staff,row_for,audit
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
    accuracy_m:float|None=Field(default=None,ge=0,le=100000)
    department_id:str|None=Field(default=None,max_length=80)
    public_listing:bool=False
    demonstration:bool=False
    name:str=Field(min_length=2,max_length=100)
    kind:str=Field(min_length=2,max_length=50)
    source:str=Field(max_length=400)
    location_id:str
    verified_until:int
    address:str|None=Field(default=None,max_length=240)
    area_served:str|None=Field(default=None,max_length=160)
    services:list[str]=Field(default_factory=list,max_length=20)
    verified_phone:str|None=Field(default=None,pattern=r"^[+0-9 ()-]{6,26}$")
    verified_email:str|None=Field(default=None,pattern=r"^[^\s@:?]+@[^\s@:?]+\.[a-zA-Z]{2,}$")
    contact_source:str|None=Field(default=None,pattern=r"^https://",max_length=400)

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
        groups=[g for g in inbox(db,actor) if g["status"] not in {"verified","rejected"}]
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

STAGES=("response_recommended","awaiting_approval","acknowledged","assigned","en_route","arrived","action_in_progress","completed")

def response_data(db,row,actor):
    from .operations import members
    from .observations import distance
    iid=row["incident_id"]
    coords=next((p for m in members(db,iid) if (p:=pin(m["location_label"]))),None)
    departments={json.loads(row["current"] or "{}").get("suggested_department")}
    departments.update(r[0] for r in db.execute("SELECT department FROM assistance WHERE incident_id=? AND state='acknowledged'",(iid,)))
    out=[]
    for desk in sorted(filter(None,departments)):
        history=[dict(r) for r in db.execute("""SELECT u.state,e.at,e.actor,e.note FROM responder_updates u
            JOIN case_events e ON e.id=u.event_id WHERE u.incident_id=? AND u.department=? ORDER BY u.id""",(iid,desk))]
        state=history[-1]["state"] if history else STAGES[0]
        can_update=actor.startswith("desk/") and actor.split("/")[1]==desk
        out.append(dict(department=desk,state=state,history=history,next=STAGES[STAGES.index(state)+1] if can_update and state!=STAGES[-1] else None))
    places=[]
    for r in resources():
        metres=distance(coords,r) if coords else None
        if r["location_id"]!=row["location_id"] and (metres is None or metres>30000):continue
        route=os.getenv("TRIVENI_MAP_ROUTE_URL","")
        if coords and urlsplit(route).scheme=="https":
            for k,v in {"lat":coords["lat"],"lon":coords["lon"],"resource_lat":r["lat"],"resource_lon":r["lon"]}.items():route=route.replace("{"+k+"}",str(v))
        else:route=None
        places.append(dict(**r,straight_line_m=metres,route=route))
    return dict(pin=coords,resources=sorted(places,key=lambda v:v["straight_line_m"] if v["straight_line_m"] is not None else float("inf")),
                routing_configured=urlsplit(os.getenv("TRIVENI_ROAD_ROUTER_URL","")).scheme=="https",departments=out,satellite=os.getenv("TRIVENI_SATELLITE_TILE_URL","") or None,attribution=os.getenv("TRIVENI_SATELLITE_CREDIT",""),responders=[dict(r) for r in db.execute("SELECT * FROM responder_positions WHERE incident_id=? AND expires>?",(iid,time.time()))])

@router.get("/cases/{cid}/response")
def response(cid:str,authorization:str=Header(default="")):
    from .coordination import actor_for
    with connection() as db:
        row=row_for(db,cid);staff(authorization)
        return response_data(db,row,actor_for(db,row,authorization,""))

class RouteRequest(Form):
    name:str=Field(max_length=100)
    source:str=Field(max_length=400)

@router.post("/cases/{cid}/assistance/road-route")
async def road_route(cid:str,body:RouteRequest,authorization:str=Header(default="")):
    from .coordination import actor_for
    base=os.getenv("TRIVENI_ROAD_ROUTER_URL","").rstrip("/")
    with connection() as db:
        row=row_for(db,cid);staff(authorization);actor=actor_for(db,row,authorization,"")
        data=response_data(db,row,actor)
    if not base or urlsplit(base).scheme!="https":raise HTTPException(503,"Road routing is unavailable.")
    place=next((r for r in data["resources"] if r["source"]==body.source and r["name"]==body.name),None)
    if not place or not data["pin"]:raise HTTPException(422,"A verified facility and a reported pin are required.")
    coords=data["pin"]
    path=f"/route/v1/driving/{place['lon']},{place['lat']};{coords['lon']},{coords['lat']}"
    try:
        async with httpx.AsyncClient(timeout=6,follow_redirects=False) as client:
            result=await client.get(base+path,params={"overview":"simplified","geometries":"geojson"})
            result.raise_for_status()
            payload=result.json()
            if payload["code"]!="Ok":raise ValueError()
            route=payload["routes"][0]
            metres,seconds=float(route["distance"]),float(route["duration"])
            points=route["geometry"]["coordinates"]
            if not all(math.isfinite(v) and v>=0 for v in (metres,seconds)) or not 2<=len(points)<=10000:raise ValueError()
            line=[(float(lat),float(lon)) for lon,lat in points]
            if not all(-90<=lat<=90 and -180<=lon<=180 for lat,lon in line):raise ValueError()
    except (httpx.HTTPError,ValueError,KeyError,IndexError,TypeError,OverflowError):
        raise HTTPException(503,"Road provider could not supply a validated route.")
    return {"road_m":metres,"travel_seconds":seconds,"line":line,"as_of":time.time(),"source":urlsplit(base).hostname}

class ResponseStep(Form):
    state:str=Field(max_length=25)
    note:str=Field(min_length=5,max_length=300)

@router.post("/cases/{cid}/assistance/response")
def step(cid:str,body:ResponseStep,authorization:str=Header(default="")):
    from .coordination import actor_for,record
    with connection(True) as db:
        row=row_for(db,cid);staff(authorization);actor=actor_for(db,row,authorization,"")
        entry=next((d for d in response_data(db,row,actor)["departments"] if d["next"]==body.state),None)
        if not entry:raise HTTPException(409,"Refresh the incident and choose the next authorized desk action.")
        ref=record(db,row,actor,"response_status",body.note,previous=entry["state"],decision={"state":body.state,"department":entry["department"]})
        db.execute("INSERT INTO responder_updates(incident_id,department,state,event_id) VALUES(?,?,?,?)",(row["incident_id"],entry["department"],body.state,ref))
        return {"state":body.state}

@router.post("/cases/{cid}/position")
def position(cid:str,body:Point|None,authorization:str=Header(default="")):
    actor=staff(authorization)
    with connection(True) as db:
        from .coordination import actor_for
        row=row_for(db,cid);actor_for(db,row,authorization,"")
        db.execute("DELETE FROM responder_positions WHERE actor=? OR expires<=?",(actor,time.time()))
        if body:
            db.execute("INSERT INTO responder_positions VALUES(?,?,?,?,?,?)",(actor,row["incident_id"],body.lat,body.lon,body.accuracy_m,time.time()+300))
        audit(db,cid,"responder_position_shared" if body else "responder_position_withdrawn",actor,entity_type="incident",entity_id=row["incident_id"],
              decision="five_minute_consent" if body else "withdrawn")
        return {"shared":bool(body)}
