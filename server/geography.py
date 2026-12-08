"""Role-scoped geographic projections of the incident inbox and public office directory."""
from collections import Counter, defaultdict
from datetime import date, datetime, time as midnight, timedelta, timezone
from math import floor
import json
import os
from pathlib import Path
import time
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from .cases import connection, desk_areas, owner, row_for, staff
from .communications import OFFICIAL
from .governance import inbox, district as district_name
from .intelligence import locations
from .observations import distance, pin
from .tactical import Resource, resources

router = APIRouter(prefix="/api")
PUBLIC_CATEGORIES = {"water", "streetlight", "power", "road", "sanitation", "municipal"}
CLOSED = {"verified", "rejected", "awaiting_feedback"}
IST = timezone(timedelta(hours=5, minutes=30))


def directory():
    if os.getenv("TRIVENI_RESOURCE_DIRECTORY"):
        rows = resources()
    else:
        path = Path(__file__).resolve().parents[1] / "data" / "public_offices.json"
        rows = [Resource.model_validate(item).model_dump() for item in json.loads(path.read_text(encoding="utf8"))]
    for r in rows:
        if r["verified_until"] <= time.time() or r["location_id"] not in locations():
            continue
        if not r.get("contact_source") or r["demonstration"]:
            r["verified_phone"] = r["verified_email"] = None
        yield dict(r, district=district_name(r["location_id"]), locality=locations()[r["location_id"]]["name"])


def offices(point, location_id, desks, listed):
    found = []
    for desk, role in desks:
        candidates = (r for r in listed if r["location_id"] == location_id and r["department_id"] == desk)
        near = min(candidates, key=lambda r: (distance(point, r), r["name"]), default=None) if point else None
        if near:
            found.append(dict(near, role=role, distance_m=distance(point, near)))
    return found


@router.get("/cases/{cid}/map")
def receipt_map(cid: str, x_case_token: str = Header(default="")):
    with connection() as db:
        row = row_for(db, cid)
        owner(row, x_case_token)
        split = db.execute("SELECT 1 FROM active_child_tickets WHERE parent=? LIMIT 1", (cid,)).fetchone()
    decision = json.loads(row["current"] or "{}")
    point = pin(row["location_label"])
    department = None if split else decision.get("suggested_department")
    matches = offices(point, row["location_id"], [(department,"primary")] if department else [],
                      [r for r in directory() if r["public_listing"]])
    office = {k:matches[0][k] for k in ("name","kind","lat","lon","demonstration","distance_m")} if matches else None
    return dict(incident_id=row["incident_id"], category=decision.get("category"), pin=point,
                location=row["location_label"], area=locations().get(row["location_id"],{}).get("name"),
                department=department, office=office, split=bool(split))


class Filters:
    def __init__(self, district: str = "", category: str = "", severity: str = "", status: str = "",
                 period: int | None = Query(None, ge=1, le=365), history: bool = False,
                 lifecycle: Literal["active","history","all"] | None = None,
                 start: date | None = None, end: date | None = None,
                 mine: bool = False, assigned: bool = False, overdue: bool = False, focus_case: str = ""):
        if start and end and start > end:
            raise HTTPException(422,"The start date must precede the end date.")
        self.start = datetime.combine(start,midnight.min,IST).timestamp() if start else (time.time()-period*86400 if period else 0)
        self.end = datetime.combine(end+timedelta(days=1),midnight.min,IST).timestamp() if end and end < date.max else float("inf")
        self.lifecycle = lifecycle or ("all" if history else "active")
        self.district, self.category, self.severity, self.status = district, category, severity, status
        self.mine, self.assigned, self.overdue = mine, assigned, overdue
        self.focus_case = focus_case

    def matches(self, item, map_category):
        closed = item["status"] in CLOSED
        return (self.start <= item["received"] < self.end and
                (self.lifecycle == "all" or closed == (self.lifecycle == "history")) and
                (not self.district or item["district"] == self.district) and
                (not self.category or self.category in (item["category"], map_category)) and
                (not self.severity or self.severity == item["priority"]) and
                (not self.status or self.status == item["status"]))


class Receipt(BaseModel):
    case_id: str = Field(min_length=1,max_length=80)
    token: str = Field(min_length=1,max_length=160)


class Wallet(BaseModel):
    receipts: list[Receipt] = Field(default_factory=list,max_length=500)


def owned_cases(db, wallet):
    ids = {}
    for proof in wallet:
        try:
            row = row_for(db,proof.case_id)
            owner(row,proof.token)
        except HTTPException as e:
            if e.status_code != 404: raise
            continue
        ids[row["id"]] = proof.case_id
        for child, in db.execute("SELECT child FROM active_child_tickets WHERE parent=?", (row["id"],)):
            ids[child] = proof.case_id
    return ids


def cell_key(entry):
    p = entry["pin"]
    return entry["district"], floor(p["lat"]*50), floor(p["lon"]*50)


def summarize_cell(key, group):
    region, y, x = key
    counts = Counter()
    categories = Counter()
    for row in group:
        counts.update(row["severity_counts"])
        categories.update(row["category_counts"])
    total = sum(counts.values())
    top_area = Counter(r["area"] or region or "Reported area" for r in group).most_common(1)[0][0]
    return dict(incident_id=f"area-{region}-{y}-{x}", case_id=None, pin=dict(lat=(y+.5)/50,lon=(x+.5)/50,accuracy_m=None),
                area=top_area,district=region,category=categories.most_common(1)[0][0],priority=min(counts),
                severity_counts=dict(counts), category_counts=dict(categories), incident_count=total,
                complaint_count=sum(r["complaint_count"] for r in group),active_count=sum(r["active_count"] for r in group),
                density="Very high" if total>=10 else "High" if total>=6 else "Moderate" if total>=3 else "Low")


def snapshot(f, actor, proofs):
    listed = list(directory())
    points, unlocated, public = [], [], defaultdict(list)
    scope = desk_areas(actor) if actor and actor.startswith("desk/") else None
    with connection() as db:
        owned = owned_cases(db, proofs)
        records = {r["id"]:r for r in db.execute("""SELECT id,location_label,safety,current,location_id,incident_id,
                        received, text,run_info FROM triage_cases WHERE id NOT IN (SELECT parent FROM active_child_tickets)
                        AND id NOT IN (SELECT child FROM withdrawn_tickets) ORDER BY received,id""")}
        progress = {r["incident_id"]:dict(r) for r in db.execute("SELECT * FROM incident_work")}
        support = defaultdict(set)
        for iid, desk in db.execute("SELECT incident_id,department FROM assistance WHERE state='acknowledged'"):
            support[iid].add(desk)
        updates, shared_updates = {}, {}
        kinds = sorted(OFFICIAL | {"verification_genuine"})
        slots = ",".join("?" for _ in kinds)
        for event in db.execute(f"""SELECT e.case_id,e.at,e.kind,e.note,p.incident_id AS shared_incident
                FROM case_events e LEFT JOIN communication_posts p ON p.event_id=e.id
                JOIN triage_cases c ON c.id=e.case_id
                WHERE e.actor NOT IN ('system','citizen','engine') AND
                ((p.event_id IS NULL AND e.kind IN ({slots})) OR
                 (p.channel='official' AND p.state='published' AND p.incident_id=c.incident_id))
                ORDER BY e.at,e.id""",kinds) if actor or owned else ():
            update = dict(at=event["at"],kind=event["kind"],note=event["note"])
            updates[event["case_id"]] = update
            if event["shared_incident"]:
                shared_updates[event["shared_incident"]] = update
        for item in inbox(db,actor or "reviewer",records.values(),progress):
            ids = item["cases"]
            own = [cid for cid in ids if cid in owned]
            exact = bool(actor or own)
            if f.mine and not own: continue
            if not exact and (item["category"] not in PUBLIC_CATEGORIES or item["priority"] not in {"P3","P4"}): continue
            if f.assigned and (not actor or not item["assignee"]): continue
            if f.overdue and (not actor or not item["overdue"] or item["first_review"] or item["status"] in CLOSED): continue
            visible = ids if actor or not own else own
            cid = f.focus_case if f.focus_case in visible else next((c for c in visible if pin(records[c]["location_label"])),visible[0])
            row = records[cid]
            point = pin(row["location_label"])
            kind = item["category"] or "other"
            collision = any("road_collision" in json.loads(records[c]["safety"]) for c in visible)
            mapped = "accident" if collision else ("medical emergency" if kind=="health" and item["priority"]=="P1" else kind)
            if not f.matches(item,mapped): continue
            entry = dict(incident_id=item["incident_id"],case_id=cid,pin=point,category=kind,map_category=mapped,
                         priority=item["priority"],status=item["status"],received=item["received"],area=item["area"],district=item["district"],
                         incident_count=1,complaint_count=len(ids),active_count=int(item["status"] not in CLOSED),
                         severity_counts={item["priority"]:1},category_counts={mapped:1})
            if exact:
                primary = json.loads(row["current"] or "{}").get("suggested_department")
                supporting = sorted(support[item["incident_id"]] - {primary})
                desks = ([(primary,"primary")] if primary else []) + [(s,"supporting") for s in supporting]
                notes = [updates[c] for c in visible if c in updates]
                if item["incident_id"] in shared_updates:
                    notes.append(shared_updates[item["incident_id"]])
                entry.update(location=row["location_label"], department=primary,supporting=supporting,
                             offices=offices(point,row["location_id"],desks,[r for r in listed if actor or r["public_listing"]]),
                             latest=max(notes,key=lambda e:e["at"],default=None),
                             receipt=owned.get(cid), case_ids=visible)
                (points if point else unlocated).append(entry)
            elif point:
                public[cell_key(entry)].append(entry)
    for key, group in public.items():
        if len(group)>=3: points.append(summarize_cell(key,group))
    cells = defaultdict(list)
    for entry in points: cells[cell_key(entry)].append(entry)
    hotspots = sorted((summarize_cell(k,g) for k,g in cells.items()),key=lambda r:(-r["incident_count"],r["incident_id"]))
    facilities = [r for r in listed if (r["public_listing"] or (actor and (scope is None or r["location_id"] in scope)))
                  and (not f.district or r["district"]==f.district)]
    return dict(points=points,hotspots=hotspots,resources=facilities,unlocated=unlocated,
                districts=sorted(v["name"] for v in locations().values() if v["kind"]=="district"),
                without_pin=len(unlocated) if actor or proofs else None,from_time=f.start,
                scope="staff" if actor else ("receipts" if proofs else "public"),as_of=time.time())


@router.get("/geography")
def geography(filters: Filters = Depends(), authorization: str = Header(default="")):
    return snapshot(filters,staff(authorization) if authorization else None,[])


@router.post("/geography")
def citizen_geography(wallet: Wallet, filters: Filters = Depends()):
    return snapshot(filters,None,wallet.receipts)
