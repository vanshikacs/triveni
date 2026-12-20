"""Durable case intake, review queue and append-only decision history in the existing SQLite store."""
from contextlib import closing, contextmanager
from contextvars import ContextVar
from hashlib import sha256
from dataclasses import asdict
import hmac
import json
import os
import re
import sqlite3
import time
import secrets
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from .datasets import database_path
from .intelligence import Extraction, Category, Urgency, VERSION, desks, deterministic, features, incident_candidates, locations, resolve, safety, ASSETS
from .model import Run, assess
from .observations import affected_count, distance, pin, reports as observations
from .intelligence import DANGER,norm
from .intake_source import Source, Recording, fingerprint, prepare_media, save_source

request_ref = ContextVar("triveni_request_ref",default=None)
request_method = ContextVar("triveni_method",default="GET")
request_path = ContextVar("triveni_path",default="")
router = APIRouter(prefix="/api")
SCHEMA = """
CREATE TABLE IF NOT EXISTS triage_incidents(id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS triage_cases(
 id TEXT PRIMARY KEY, receipt TEXT NOT NULL UNIQUE, owner_hash TEXT NOT NULL, text TEXT NOT NULL,
 location_id TEXT, location_label TEXT NOT NULL, received REAL NOT NULL, stage TEXT NOT NULL,
 safety TEXT NOT NULL, incident_id TEXT NOT NULL REFERENCES triage_incidents(id), original TEXT, current TEXT,
 run_info TEXT, candidates TEXT NOT NULL DEFAULT '[]', revision INTEGER NOT NULL DEFAULT 0,
 lease TEXT, lease_until REAL, reviewed INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS triage_location_time ON triage_cases(location_id,received);
CREATE TABLE IF NOT EXISTS triage_log(
 seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL,
 actor TEXT NOT NULL, action TEXT NOT NULL, payload TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS triage_log_by_case ON triage_log(case_id,seq);
CREATE TRIGGER IF NOT EXISTS triage_log_immutable_update BEFORE UPDATE ON triage_log
 BEGIN SELECT RAISE(ABORT,'immutable audit'); END;
CREATE TRIGGER IF NOT EXISTS triage_log_immutable_delete BEFORE DELETE ON triage_log
 BEGIN SELECT RAISE(ABORT,'immutable audit'); END;
CREATE TABLE IF NOT EXISTS triage_examples(
 decision_seq INTEGER PRIMARY KEY REFERENCES triage_log(seq), approved_at REAL NOT NULL, value TEXT NOT NULL);
"""


@contextmanager
def connection(write=False):
    db = sqlite3.connect(database_path(), timeout=8)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()


def initialize():
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    accounts=json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}")
    from .intelligence import directory
    valid={d["id"] for d in directory()["departments"]}
    seen={os.getenv("TRIVENI_OFFICER_TOKEN"),os.getenv("TRIVENI_REVIEWER_TOKEN")}
    for alias,account in accounts.items():
        token=account.get("token","")
        areas=account.get("location_ids")
        role=account.get("role","department_officer")
        responder_desks={"police_responder":"TRV-police","medical_responder":"TRV-health","fire_responder":"TRV-fire","municipal_responder":"TRV-municipal"}
        if role not in {"department_officer","department_supervisor","emergency_operator","auditor","district_administrator",*responder_desks}:
            raise ValueError("Unknown staff role in TRIVENI_DESK_ACCOUNTS.")
        if role in responder_desks and account.get("department")!=responder_desks[role] or role=="district_administrator" and not areas:
            raise ValueError("Configure matching responder departments and explicit district administrator areas.")
        if areas is not None and (not isinstance(areas,list) or not areas or any(not isinstance(i,str) or i not in locations() for i in areas)):
            raise ValueError("Desk location_ids must contain verified LGD identifiers.")
        if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,45}",alias) or account.get("department") not in valid
                or len(token)<24 or token in seen):
            raise ValueError("Configure distinct private tokens, valid aliases and directory desks in TRIVENI_DESK_ACCOUNTS.")
        seen.add(token)
    with closing(sqlite3.connect(path,timeout=8)) as setup:
        setup.execute("PRAGMA journal_mode=WAL")
    with connection() as db:
        db.executescript(SCHEMA)
        db.executescript((Path(__file__).parent/"migrations/003_operations.sql").read_text(encoding="utf8"))
        db.executescript((Path(__file__).parent/"migrations/005_coordination.sql").read_text(encoding="utf8"))
        db.executescript((Path(__file__).parent/"migrations/006_governance.sql").read_text(encoding="utf8"))
        db.executescript((Path(__file__).parent/"migrations/007_workflow.sql").read_text(encoding="utf8"))
        db.executescript((Path(__file__).parent/"migrations/008_experience.sql").read_text(encoding="utf8"))
        db.executescript((Path(__file__).parent/"migrations/009_preview.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=10").fetchone():
            db.executescript((Path(__file__).parent/"migrations/010_recognition.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=11").fetchone():
            db.executescript((Path(__file__).parent/"migrations/011_integration.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=12").fetchone():
            db.executescript((Path(__file__).parent/"migrations/012_channels.sql").read_text(encoding="utf8"))

        if not db.execute("SELECT 1 FROM schema_versions WHERE version=13").fetchone():
            db.executescript((Path(__file__).parent/"migrations/013_progress.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=14").fetchone():
            db.executescript((Path(__file__).parent/"migrations/014_wa_receipts.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=15").fetchone():
            db.executescript((Path(__file__).parent/"migrations/015_wa_lifecycle.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=16").fetchone():
            db.executescript((Path(__file__).parent/"migrations/016_citizen_identity.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=17").fetchone():
            db.executescript((Path(__file__).parent/"migrations/017_intake_sources.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=18").fetchone():
            db.executescript((Path(__file__).parent/"migrations/018_staff_directory.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=19").fetchone():
            db.executescript((Path(__file__).parent/"migrations/019_local_activity.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=20").fetchone():
            db.executescript((Path(__file__).parent/"migrations/020_observation_recognition.sql").read_text(encoding="utf8"))
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=21").fetchone():
            db.executescript((Path(__file__).parent/"migrations/021_receipt_push.sql").read_text(encoding="utf8"))
    # Reconcile the boot-time operator configuration without persisting credentials.
    principals=[("desk/"+a["department"]+"/"+alias,a.get("role","department_officer"),
                 a["department"],json.dumps(a["location_ids"]) if a.get("location_ids") else None)
                for alias,a in accounts.items()]
    officer=os.getenv("TRIVENI_OFFICER_TOKEN","")
    reviewer=os.getenv("TRIVENI_REVIEWER_TOKEN","")
    if len(officer)>=24:
        principals.append(("officer",profile("officer"),None,None))
    if len(reviewer)>=24 and reviewer!=officer:
        principals.append(("reviewer","state_administrator",None,None))
    with connection(True) as db:
        db.execute("UPDATE staff_profiles SET enabled=0")
        db.executemany("""INSERT INTO staff_profiles VALUES(?,?,?,?,1) ON CONFLICT(actor) DO UPDATE SET
              role=excluded.role,department=excluded.department,location_ids=excluded.location_ids,enabled=1""",principals)

def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def link_candidates(db,row,category):
    # A later caption can distinguish two assets. Use observation times for the incident window.
    reports=db.execute("""SELECT id,incident_id,text,location_id,location_label,received,json_extract(current,'$.category') AS category
        FROM triage_cases WHERE location_id=? AND received BETWEEN ? AND ? AND incident_id!=?
        AND json_extract(current,'$.category')=? ORDER BY received DESC LIMIT 250""",
        (row["location_id"],row["received"]-72*3600,row["received"]+72*3600,row["incident_id"],category)).fetchall()
    ids=[row["id"]]+[r["id"] for r in reports]
    captions={cid:[] for cid in ids}
    placeholders=",".join("?" for _ in ids)
    for caption in db.execute(f"SELECT case_id,id,caption FROM case_evidence WHERE case_id IN ({placeholders}) AND actor='citizen' ORDER BY at",ids):
        captions[caption["case_id"]].append(caption)
    def with_captions(r):
        items=captions[r["id"]]
        return {**dict(r),"text":" ".join([r["text"]]+[c["caption"] for c in items]),"captions":[c["id"] for c in items]}
    current=with_captions(row)
    point=pin(row["location_label"])
    peers=[]
    distances={}
    for r in reports:
        other=pin(r["location_label"])
        if point and other:
            meters=distance(point,other)
            if meters>300+(point["accuracy_m"] or 0)+(other["accuracy_m"] or 0):
                continue
            distances["report:"+r["id"]]=meters
        peers.append(with_captions(r))
    matches=incident_candidates(current["text"],category,row["location_id"],row["received"],peers)
    sources={"report:"+r["id"]:r["captions"] for r in peers}
    for match in matches:
        match["incident_pin_distance_m"]=distances.get(match["evidence_ref"])
        match["evidence_refs"]=["report:"+row["id"],match["evidence_ref"],*current["captions"],*sources[match["evidence_ref"]]]
    return matches


def audit(db, cid, action, actor, **fields):
    fields.setdefault("evidence_refs", ["report:"+cid])
    fields.setdefault("entity_type", "case")
    fields.setdefault("entity_id", cid)
    fields.setdefault("correlation_id", request_ref.get() or uuid4().hex)
    fields.setdefault("source", "citizen-reported" if actor=="citizen" else
                      "rules" if actor=="rules" else "AI-inferred" if actor=="engine" and not fields.get("fallback") else
                      "system" if actor in {"engine","system"} else "officer-verified")
    fields.setdefault("role", "department" if actor.startswith("desk/") else actor)
    fields.setdefault("previous", None)
    fields.setdefault("decision", None)
    entry=db.execute("INSERT INTO triage_log(case_id,at,actor,action,payload) VALUES(?,?,?,?,?)",
               (cid, time.time(), actor, action, dump(fields)))
    from .notifications import enqueue
    enqueue(db,cid,action,str(entry.lastrowid),fields)
    from .community import on_case_event
    on_case_event(db,cid,action,entry.lastrowid)
    return entry.lastrowid


def row_for(db, cid):
    row = db.execute("SELECT * FROM triage_cases WHERE id=?", (cid,)).fetchone()
    if not row:
        raise HTTPException(404, "Case unavailable.")
    return row


def digest(token):
    return sha256(token.encode()).hexdigest()


def owner(row, token):
    if not token or not hmac.compare_digest(row["owner_hash"], digest(token)):
        with connection() as db:
            if not token or not db.execute("""SELECT 1 FROM citizen_wallet WHERE recovery_hash=? AND
                    (case_id=? OR case_id=(SELECT parent FROM child_tickets WHERE child=?))
                    UNION ALL SELECT 1 FROM wa_case_sources WHERE case_id=? AND web_hash=?
                    UNION ALL SELECT 1 FROM wallet_grants g JOIN citizen_sessions s ON s.hash=g.session_hash
                    WHERE g.token_hash=? AND s.expires>? AND
                    (g.case_id=? OR g.case_id=(SELECT parent FROM child_tickets WHERE child=?))""",
                    (digest(token),row["id"],row["id"],row["id"],digest(token),
                     digest(token),time.time(),row["id"],row["id"])).fetchone():
                raise HTTPException(404, "Case unavailable.")


def profile(actor):
    if actor=="officer" and os.getenv("TRIVENI_CENTRAL_INTAKE")=="1":return "central_grievance_officer"
    if actor.startswith("desk/"):
        return json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}").get(actor.split("/")[2],{}).get("role","department_officer")
    return "state_administrator" if actor=="reviewer" else "emergency_operator"


def raw_actor(header, *, reviewer=False):
    officer = os.getenv("TRIVENI_OFFICER_TOKEN", "")
    admin = os.getenv("TRIVENI_REVIEWER_TOKEN", "")
    supplied = (header or "").removeprefix("Bearer ")
    if header and header.startswith("Bearer "):
        if len(admin) >= 24 and admin != officer and hmac.compare_digest(digest(admin), digest(supplied)):
            return "reviewer"
        if not reviewer and len(officer) >= 24 and hmac.compare_digest(digest(officer), digest(supplied)):
            return "officer"
        if not reviewer:
            accounts = json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}")
            for alias, account in accounts.items():
                secret = account["token"]
                if len(secret) >= 24 and hmac.compare_digest(digest(secret), digest(supplied)):
                    return "desk/"+account["department"]+"/"+alias
    raise HTTPException(403, "Authorized staff credential required.")


def staff(header, *, reviewer=False):
    supplied=(header or "").removeprefix("Bearer ")
    if supplied.startswith("TS-") and header.startswith("Bearer "):
        with connection() as db:
            entry=db.execute("SELECT * FROM staff_sessions WHERE hash=? AND expires>?",(digest(supplied),time.time())).fetchone()
        if not entry:
            raise HTTPException(403,"Staff session expired. Sign in again.")
        actor=entry["actor"]
        key=(json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}").get(actor.split("/")[-1],{}).get("token","") if actor.startswith("desk/")
             else os.getenv("TRIVENI_REVIEWER_TOKEN" if actor=="reviewer" else "TRIVENI_OFFICER_TOKEN",""))
        if not key or digest(key)!=entry["credential_digest"] or reviewer and actor!="reviewer" or (
                actor.startswith("desk/") and json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}").get(actor.split("/")[-1],{}).get("department")!=actor.split("/")[1]):
            raise HTTPException(403,"Staff access unavailable.")
    else:
        actor=raw_actor(header,reviewer=reviewer)
    export=request_path.get()=="/api/officer/export"
    if profile(actor) in {"auditor","district_administrator"} and request_method.get() not in {"GET","HEAD"} and not export:
        raise HTTPException(403,"This account has read-only access.")
    if profile(actor).endswith("_responder") and request_method.get()=="POST" and not any(
            p in request_path.get() for p in ("/relay/","/assistance/","/interpret","/position","/communications")):
        raise HTTPException(403,"Responder access is limited to invited consultations and handovers.")
    return actor


@router.post("/staff/login")
def login(authorization:str=Header(default=""),request:Request=None):
    tenant=getattr(request.app.state,"presentation",None) if request else None
    if tenant and authorization.startswith("Bearer ") and hmac.compare_digest(authorization[7:].encode(),tenant.pin.encode()):
        authorization="Bearer "+tenant.officer
    actor=raw_actor(authorization)
    token="TS-"+secrets.token_urlsafe(32)
    expires=time.time()+3600
    with connection(True) as db:
        db.execute("DELETE FROM staff_sessions WHERE expires<=?",(time.time(),))
        db.execute("INSERT INTO staff_sessions VALUES(?,?,?,?)",(digest(token),actor,digest(authorization[7:]),expires))
    parts=actor.split("/")
    return dict(token=token,expires=expires,role=parts[0],profile=profile(actor),identity=parts[-1],department=parts[1] if len(parts)>1 else None)


@router.post("/staff/logout")
def logout(authorization:str=Header(default="")):
    with connection(True) as db:
        db.execute("DELETE FROM staff_sessions WHERE hash=?",(digest(authorization.removeprefix("Bearer ")),))
    return {"signed_out":True}


@router.get("/officer/session")
def session(authorization: str = Header(default="")):
    actor=staff(authorization)
    parts=actor.split("/")
    return {"role":parts[0],"profile":profile(actor),"department":parts[1] if len(parts)>1 else None,
            "identity":parts[-1]}


def allowed(actor, row):
    if not actor.startswith("desk/"):
        return True
    areas=desk_areas(actor)
    return ((profile(actor)=="district_administrator" or json.loads(row["current"] or "{}").get("suggested_department") == actor.split("/")[1])
            and (areas is None or row["location_id"] in areas))


def desk_areas(actor):
    if actor.startswith("desk/"):
        return json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}")[actor.split("/")[2]].get("location_ids")


def scoped(actor, row):
    if not allowed(actor, row):
        raise HTTPException(404, "Case unavailable.")
    return row


def present(row, *, internal=False):
    data = {k: row[k] for k in ("id", "received", "stage", "location_id", "incident_id", "revision")}
    for k in ("safety", "current", "original", "run_info", "candidates"):
        if internal or k not in {"original", "candidates"}:
            data[k] = json.loads(row[k]) if row[k] else None
    if internal:
        data.update(text=row["text"], location_label=row["location_label"])
    if data.get("current"):
        d = data["current"]
        assets = features(row["text"],ASSETS) - {"gate"}
        d["subcategory"] = next(iter(assets)) if len(assets)==1 else None
        d["potential_incident_ids"] = [c["incident_id"] for c in json.loads(row["candidates"])] if internal else []
        d["evidence_refs"] = ["report:"+row["id"]]
        candidates=sorted({desk for tag in d.get("emergency_indicators",data["safety"]) if tag in DANGER for desk in desks(DANGER[tag][0],row["location_id"])})
        d.update(**observations(row["text"]),normalized_description=norm(row["text"]),reported_position=pin(row["location_label"]),
                 secondary_departments=[v for v in candidates if v!=d["suggested_department"]],
                 decision_basis="Officer review" if row["reviewed"] else "Safety screen and jurisdiction validation",
                 severity="possible immediate danger" if d["urgency"]=="P1" else "no immediate danger identified")
        d["clarification_question"] = ("Which village, ward or nearby landmark is affected?" if not row["location_id"]
                                      else "What happened and which asset is affected?" if d.get("missing_information") or d.get("uncertainty") else None)
    return data


from .clarifications import Answer, combined as clarified_text, next_question

class Intake(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    text: str = Field(min_length=1, max_length=4000)
    emergency: bool = False
    location_id: str | None = Field(default=None, max_length=90)
    location: str = Field(default="", max_length=300)
    answers: list[Answer] = Field(default_factory=list,max_length=3)
    preferred_language: Literal["en","hi","hinglish","awa","bho"] | None = None


def preview_input(body):
    return dump([clarified_text(body.text,body.answers),resolve(body.location_id,body.location),body.location,body.emergency])


@router.post("/intake-preview")
async def preview(body:Intake,x_case_token:str=Header(min_length=32,max_length=160)):
    if body.location_id and body.location_id not in locations():
        raise HTTPException(422,"Unknown administrative area.")
    payload=preview_input(body)
    rid=str(body.request_id)
    now=time.time()
    with connection(True) as db:
        db.execute("DELETE FROM intake_previews WHERE expires<=?",(now,))
        previous=db.execute("SELECT * FROM intake_previews WHERE id=?",(rid,)).fetchone()
        if previous:
            if previous["owner_hash"]!=digest(x_case_token) or previous["payload"]!=payload:
                raise HTTPException(409,"Please start a new preview for the edited report.")
            if previous["result"]:return preview_view(json.loads(previous["result"]),body)
            if previous["lease_until"]>now:raise HTTPException(409,"Assessment in progress. Try again shortly.")
        db.execute("""INSERT INTO intake_previews VALUES(?,?,?,?,?,NULL) ON CONFLICT(id) DO UPDATE SET
                    expires=excluded.expires,lease_until=excluded.lease_until""",
                   (rid,digest(x_case_token),payload,now+86400,now+60))
    loc=resolve(body.location_id,body.location)
    try:
        run=await assess(clarified_text(body.text,body.answers),loc,body.location)
    except Exception:
        run=Run(deterministic(clarified_text(body.text,body.answers),loc,body.location),None,"analysis_interrupted",0,None,0)
    result=asdict(run);result["decision"]=run.decision.model_dump()
    with connection(True) as db:
        db.execute("UPDATE intake_previews SET result=? WHERE id=? AND lease_until=?",(dump(result),rid,now+60))
    return preview_view(result,body)


def preview_view(result,body):
    decision=dict(result["decision"])
    if body.emergency and decision["urgency"]!="P1":
        decision.update(urgency="P1",emergency_indicators=["other_immediate_danger"])
    from .tickets import separate_faults
    issues=separate_faults(body.text,resolve(body.location_id,body.location),body.location,bool(decision.get("emergency_indicators")))
    from .observations import duration
    loc=resolve(body.location_id,body.location)
    related=False
    if loc and decision["category"] in {"water","streetlight","road","power","municipal","sanitation"} and not decision.get("emergency_indicators"):
        draft=dict(id="preview",incident_id="preview",text=body.text,location_id=loc,location_label=body.location,received=time.time())
        with connection() as db:related=bool(link_candidates(db,draft,decision["category"]))
    return {"reported_duration":duration(clarified_text(body.text,body.answers)),"possible_related":related,"question":next_question(body,decision),"proposed_tickets":list(issues),"decision":decision,"normalized":norm(body.text),"fallback":result["fallback"],"model":result["model"],
            "reported_people":affected_count(body.text),"rule_version":VERSION}


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=0)
    category: Category
    urgency: Urgency
    department: str | None
    location_id: str | None = Field(default=None, max_length=90)
    incident_id: str | None = Field(default=None, max_length=90)
    reason: str = Field(min_length=5, max_length=240)
    danger_reassessed: bool = False
    link_action: Literal["review","reject","separate"] = "review"


def read_answers(db,cid):
    row=db.execute("SELECT answers FROM intake_answers WHERE case_id=?",(cid,)).fetchone()
    return [Answer.model_validate(a) for a in json.loads(row[0])] if row else []

class WebIntake(Intake):
    source: Source | None = None
    share_local_issue: bool = False

class MediaIntake(WebIntake):
    photo: str | None = Field(default=None,min_length=8,max_length=16777216)
    recording: Recording | None = None

def receive(body: Intake, x_case_token: str, authorization: str = "", *, channel="api"):
    if body.location_id is not None and body.location_id not in locations():
        raise HTTPException(422, "Unknown LGD location.")
    loc = resolve(body.location_id, body.location)
    photo,audio=prepare_media(body)
    signature=fingerprint(body,channel)
    with connection(True) as db:
        from .accounts import citizen_alias, link_receipt
        alias = citizen_alias(db, authorization) if authorization else None
        if channel=="web" and os.getenv("TRIVENI_CENTRAL_INTAKE")=="1" and not alias:
            raise HTTPException(403,"Sign in to your presentation citizen account before submitting.")
        if getattr(body,"share_local_issue",False) and not alias:
            raise HTTPException(403,"Sign in to invite local observations.")
        existing = db.execute("SELECT * FROM triage_cases WHERE receipt=?", (str(body.request_id),)).fetchone()
        if existing:
            owner(existing, x_case_token)
            intake_event = db.execute("SELECT payload FROM triage_log WHERE case_id=? AND action='received' ORDER BY seq LIMIT 1",
                                      (existing["id"],)).fetchone()
            initial_loc = json.loads(intake_event["payload"]).get("location_id", existing["location_id"])
            if (existing["text"], initial_loc, existing["location_label"],json.loads(intake_event["payload"]).get("emergency",False)) != (body.text, loc, body.location,body.emergency):
                raise HTTPException(409, "This submission key already belongs to another report.")
            cid = existing["id"]
            if read_answers(db,cid)!=body.answers:raise HTTPException(409,"This receipt already contains different clarification answers.")
            saved=db.execute("SELECT fingerprint FROM intake_sources WHERE case_id=?",(cid,)).fetchone()
            if saved and saved[0]!=signature or not saved and (photo or audio):
                raise HTTPException(409,"This receipt already belongs to a different submission.")
        else:
            cid = "TC-"+body.request_id.hex
            incident = "TI-"+cid[3:]
            db.execute("INSERT INTO triage_incidents VALUES(?)", (incident,))
            db.execute("""INSERT INTO triage_cases(id,receipt,owner_hash,text,location_id,location_label,received,
                       stage,safety,incident_id) VALUES(?,?,?,?,?,?,?,'received','[]',?)""",
                       (cid,str(body.request_id),digest(x_case_token),body.text,loc,body.location,time.time(),incident))
            if body.answers:
                db.execute("INSERT INTO intake_answers VALUES(?,?)",(cid,dump([a.model_dump() for a in body.answers])))
            if body.emergency:
                db.execute("UPDATE triage_cases SET safety=? WHERE id=?",(dump(["other_immediate_danger"]),cid))
            audit(db, cid, "received", "citizen",location_id=loc,emergency=body.emergency,decision={"stage":"received","incident_id":incident},
                  reason="Citizen submitted a new report.")
            save_source(db,cid,body,channel,photo,audio,signature)
            if getattr(body,"share_local_issue",False):
                db.execute("INSERT INTO local_issues(case_id,id) VALUES(?,?)",(cid,"LI-"+uuid4().hex))
        if alias:
            link_receipt(db, cid, alias)
        # Intake, ownership and the initial safety screen commit before model inference.
        if db.execute("SELECT 1 FROM triage_log WHERE case_id=? AND action='safety_screened'", (cid,)).fetchone():
            return present(row_for(db,cid))
        findings, flags = safety(clarified_text(body.text,body.answers))
        indicators = [item[0] for item in findings]
        if body.emergency and not indicators:
            indicators.append("other_immediate_danger")
            flags.append("citizen_requested_urgent_review")
        db.execute("UPDATE triage_cases SET safety=? WHERE id=?", (dump(indicators), cid))
        audit(db, cid, "safety_screened", "rules", rule_version=VERSION, indicators=indicators,
              uncertainty=flags, urgency="P1" if indicators else None,decision={"indicators":indicators},
              reason="Screened original report for immediate danger.")
        return present(row_for(db, cid))


@router.post("/cases")
def intake(body: WebIntake, tasks: BackgroundTasks, x_case_token: str = Header(min_length=32,max_length=160),
           authorization: str = Header(default="")):
    receipt = receive(body,x_case_token,authorization,channel="web")
    if receipt["stage"] == "received":
        tasks.add_task(start_received,receipt["id"],x_case_token)
    return receipt

@router.post("/cases/with-media")
def media_intake(body: MediaIntake, tasks: BackgroundTasks, x_case_token: str = Header(min_length=32,max_length=160),
                 authorization: str = Header(default="")):
    if not body.photo and not body.recording:
        raise HTTPException(422,"Select an attachment.")
    return intake(body,tasks,x_case_token,authorization)


async def start_received(cid, token):
    try:
        await process(cid,token,"",only_received=True)
    except HTTPException as exc:
        if exc.status_code != 409:
            raise


@router.get("/cases/{cid}")
def get_case(cid: str, x_case_token: str = Header(default="")):
    with connection() as db:
        row = row_for(db, cid)
        owner(row, x_case_token)
        return present(row)


@router.post("/cases/{cid}/process")
async def retry_analysis(cid: str, x_case_token: str = Header(default=""), authorization: str = Header(default="")):
    return await process(cid,x_case_token,authorization)


async def recover_pending():
    """Recover interrupted analysis from disk. The lease arbitrates with an owner's retry."""
    now=time.time()
    with connection() as db:
        ids=[r[0] for r in db.execute("""SELECT id FROM triage_cases
             WHERE (stage='received' AND received<?) OR (stage='processing' AND COALESCE(lease_until,0)<=?)
             ORDER BY received LIMIT 12""",(now-60,now))]
    for cid in ids:
        try:
            await process(cid,"","",recovering=True)
        except HTTPException as exc:
            if exc.status_code!=409:
                raise


async def process(cid: str, x_case_token: str, authorization: str, *, only_received=False, recovering=False):
    with connection(True) as db:
        row = row_for(db, cid)
        if recovering:
            if row["stage"] not in {"received","processing"}:
                return present(row)
        elif authorization:
            scoped(staff(authorization), row)
        else:
            owner(row, x_case_token)
        if only_received and row["stage"] != "received":
            return present(row)
        if row["stage"] in {"reviewed", "recommended", "urgent_review", "manual_review"} and row["current"]:
            return present(row)
        if row["lease"] and row["lease_until"] > time.time():
            raise HTTPException(409, "Analysis in progress. Refresh this receipt.")
        lease = uuid4().hex
        db.execute("UPDATE triage_cases SET lease=?, lease_until=?,stage='processing' WHERE id=?",
                   (lease, time.time()+45, cid))
        audit(db, cid, "analysis_started", "system", rule_version=VERSION,previous=row["stage"],decision="processing",
              reason="Analysis lease acquired.")
        content=clarified_text(row["text"],read_answers(db,cid))
        image=db.execute("SELECT e.jpeg FROM intake_photos p JOIN case_evidence e ON e.id=p.evidence_id WHERE p.case_id=?",(cid,)).fetchone()
        cached=None
        if only_received or recovering:
            preview_row=db.execute("SELECT * FROM intake_previews WHERE id=? AND expires>?",(row["receipt"],time.time())).fetchone()
            received=db.execute("SELECT payload FROM triage_log WHERE case_id=? AND action='received' ORDER BY seq LIMIT 1",(cid,)).fetchone()
            fingerprint=dump([content,row["location_id"],row["location_label"],json.loads(received[0]).get("emergency",False)])
            if preview_row and preview_row["owner_hash"]==row["owner_hash"] and preview_row["payload"]==fingerprint and preview_row["result"]:
                cached=json.loads(preview_row["result"])
                audit(db,cid,"citizen_preview_confirmed","citizen",rule_version=VERSION)
    started = time.perf_counter()
    try:
        from .datasets import channel_exercise
        vision=bool(image and os.getenv("TRIVENI_VISION_ENABLED")=="1" and not channel_exercise.get())
        if vision:
            run=await assess(content,row["location_id"],row["location_label"],photo=image[0])
        elif cached:
            run=Run(**{**cached,"decision":Extraction.model_validate(cached["decision"])})
        elif channel_exercise.get():
            run=await assess(content,row["location_id"],row["location_label"],use_model=False)
        else:
            run=await assess(content,row["location_id"],row["location_label"])
    except Exception:
        # Preserve the safety floor even if a provider adapter fails unexpectedly.
        d = deterministic(content, row["location_id"], row["location_label"])
        run = Run(d,None,"analysis_interrupted",round((time.perf_counter()-started)*1000,2),None,0)
    d = run.decision
    scores,semantic_state={},None
    if not channel_exercise.get() and os.getenv("TRIVENI_EMBEDDING_MODEL") and row["lease"] is None:
        from .semantic import similarities
        with connection() as db:
            preliminary=link_candidates(db,row,d.category)
            peers={v["evidence_ref"]:row_for(db,v["evidence_ref"].removeprefix("report:"))["text"] for v in preliminary}
        scores,semantic_state=await similarities(row["text"],peers)
    with connection(True) as db:
        current = row_for(db, cid)
        if image:
            observations=getattr(d,"observations",[])
            visual=(cid,"provider_observed" if observations else "provider_failed" if vision else "officer_review",
                    run.model if vision else None,dump(observations))
            if current["lease"]==lease:
                db.execute("INSERT OR REPLACE INTO photo_assessments VALUES(?,?,?,?)",visual)
            else:
                db.execute("INSERT OR IGNORE INTO photo_assessments VALUES(?,?,?,?)",visual)
        if current["lease"] != lease:
            db.execute("UPDATE triage_cases SET original=COALESCE(original,?),run_info=COALESCE(run_info,?) WHERE id=?",
                       (d.model_dump_json(),dump(run.audit()),cid))
            audit(db,cid,"analysis_superseded","engine",**run.audit())
            return present(row_for(db,cid))
        candidates = link_candidates(db,current,d.category)
        if semantic_state:
            for item in candidates:
                item["semantic_similarity"]=scores.get(item["evidence_ref"])
            candidates.sort(key=lambda v:v.get("semantic_similarity") if v.get("semantic_similarity") is not None else -2,reverse=True)
            audit(db,cid,"semantic_rerank","engine",model_version=os.getenv("TRIVENI_EMBEDDING_MODEL"),
                  decision=semantic_state,evidence_refs=[v["evidence_ref"] for v in candidates])
        stage = ("fallback_review" if run.fallback else "urgent_review" if d.urgency=="P1" else
                 "manual_review" if d.uncertainty or d.missing_information or candidates else "recommended")
        metadata = run.audit()
        if image:
            metadata["photo_state"] = visual[1]
        place=locations().get(current["location_id"],{}).get("name")
        metadata["suggested_title"]=(d.category.capitalize()+" issue" if d.category!="other" else "Civic report")+(" · "+place if place else "")
        metadata["jurisdiction"]=current["location_id"]
        metadata["next_action"]=("Urgent officer review" if d.urgency=="P1" else "Confirm location and routing" if not d.suggested_department else "Review evidence and confirm assignment")
        decision = d.model_dump_json()
        # An explicitly activated, reviewed example can only recommend a verified local desk.
        # Combine exact jurisdiction and matching asset with the engine's existing category.
        from .governance import reviewed_route
        proposed = reviewed_route(db, current, d)
        effective = decision
        if proposed:
            effective = dump({**d.model_dump(), "category":proposed["category"], "suggested_department":proposed["department"]})
            stage = "fallback_review" if run.fallback else "manual_review"
            if d.category != proposed["category"]:
                candidates = []
            audit(db,cid,"routing_rule_applied","rules",rule_version=proposed["version"],
                  previous={"department":d.suggested_department},decision={"department":proposed["department"]},
                  reason="Approved rule matched the previous category, asset and jurisdiction.")
        extra=set(json.loads(current["safety"]))-set(d.emergency_indicators)
        if extra:
            combined=json.loads(effective)
            combined.update(urgency="P1",emergency_indicators=sorted(set(d.emergency_indicators)|extra),
                            uncertainty=list(dict.fromkeys(d.uncertainty+["updated_hazard_requires_review"])))
            effective=dump(combined)
            stage="urgent_review"
        db.execute("""UPDATE triage_cases SET current=?,original=COALESCE(original,?),run_info=?,stage=?,candidates=?,safety=?,
                   lease=NULL,lease_until=NULL,revision=revision+1 WHERE id=?""",
                   (effective,decision,dump(metadata),stage,dump(candidates),dump(json.loads(effective)["emergency_indicators"]),cid))
        audit(db,cid,"department_recommended","rules" if run.fallback else "engine",
              previous={"department":json.loads(current["current"] or "{}").get("suggested_department")},
              decision={"department":json.loads(effective)["suggested_department"]},model_version=run.model,
              reason="Checked category and location against the jurisdiction directory.")
        audit(db, cid, "analysis_failed" if run.fallback else "analysis_completed", "engine", **metadata,
              previous="processing",decision=stage,reason=run.fallback or "Structured extraction validated.")
        if run.fallback:
            audit(db,cid,"fallback_queued","rules",**metadata,decision=stage,reason=run.fallback)
        if candidates:
            audit(db,cid,"links_proposed","rules", candidates=candidates,rule_version=VERSION,
                  decision=[v["incident_id"] for v in candidates],reason="Shared asset, marker, area and landmark within the time window.")
        if "road_collision" in json.loads(effective)["emergency_indicators"]:
            from .coordination import record
            primary=json.loads(effective)["suggested_department"]
            for cat in ("health","police"):
                for desk in desks(cat,current["location_id"]):
                    if not primary or desk==primary:continue
                    reason="Internal accident assistance review requested."
                    now=time.time()
                    if db.execute("INSERT OR IGNORE INTO assistance VALUES(?,?,?,?,'requested',?,?,?)",
                                  (secrets.token_hex(16),current["incident_id"],cid,desk,reason,now,now)).rowcount:
                        record(db,current,"rules","assistance_requested",reason,decision={"department":desk,"state":"requested"})
        from .tickets import split_independent
        split_independent(db,row_for(db,cid))
        return present(row_for(db,cid))


@router.get("/officer/cases")
def queue(authorization: str = Header(default="")):
    actor = staff(authorization)
    with connection() as db:
        rows = db.execute("""SELECT * FROM triage_cases ORDER BY reviewed,
            CASE WHEN json_extract(current,'$.urgency')='P1' OR safety!='[]' THEN 0 ELSE 1 END, received DESC""")
        return [present(r, internal=True) for r in rows if allowed(actor,r)]


@router.get("/officer/cases/{cid}/audit")
def history(cid: str, authorization: str = Header(default="")):
    actor = staff(authorization)
    with connection() as db:
        scoped(actor,row_for(db, cid))
        return [dict(seq=r["seq"],at=r["at"],actor=r["actor"],action=r["action"],**json.loads(r["payload"]))
                for r in db.execute("SELECT * FROM triage_log WHERE case_id=? ORDER BY seq", (cid,))]


@router.post("/officer/cases/{cid}/decision")
def correct(cid: str, body: Correction, authorization: str = Header(default="")):
    actor = staff(authorization)
    with connection(True) as db:
        row = scoped(actor,row_for(db, cid))
        if row["revision"] != body.revision:
            raise HTTPException(409, "Case changed. Refresh before reviewing.")
        loc = body.location_id if "location_id" in body.model_fields_set else row["location_id"]
        if loc is not None and loc not in locations():
            raise HTTPException(422,"Unknown LGD location.")
        areas=desk_areas(actor)
        if areas is not None and loc not in areas:
            raise HTTPException(403,"Central review required to change this jurisdiction.")
        if body.department and body.department not in desks(body.category,loc):
            raise HTTPException(422, "Desk outside category or verified jurisdiction.")
        prior = json.loads(row["current"] or "{}")
        if (row["safety"] != "[]" or prior.get("urgency") == "P1") and body.urgency != "P1" and not body.danger_reassessed:
            raise HTTPException(422,"Explicitly reassess the reported danger before lowering urgency.")
        incident = row["incident_id"] if "incident_id" not in body.model_fields_set else (body.incident_id or "TI-"+cid[3:])
        if body.link_action == "reject":
            incident = row["incident_id"]
        elif body.link_action == "separate":
            # The lead report can share its original incident with other citizens.
            incident = "TI-"+uuid4().hex
            db.execute("INSERT INTO triage_incidents VALUES(?)",(incident,))
        if not db.execute("SELECT 1 FROM triage_incidents WHERE id=?",(incident,)).fetchone():
            raise HTTPException(422,"Unknown incident.")
        changed_link = incident != row["incident_id"]
        if changed_link:
            siblings = db.execute("SELECT * FROM triage_cases WHERE incident_id=? AND id!=?", (incident,cid)).fetchall()
            if any(not allowed(actor,r) for r in siblings):
                raise HTTPException(404,"Incident unavailable.")
            if any(r["location_id"] != loc or json.loads(r["current"] or "{}").get("suggested_department") != body.department or
                   json.loads(r["current"] or "{}").get("category") != body.category for r in siblings):
                raise HTTPException(409,"Linked cases need a common verified area and department.")
            if not siblings and body.link_action!="separate" and incident != "TI-"+cid[3:]:
                raise HTTPException(422,"Select an active incident or this report's original incident.")
        if changed_link and body.link_action!="separate" and db.execute("SELECT 1 FROM incident_work WHERE incident_id IN (?,?) AND cycle>0",
                                       (incident,row["incident_id"])).fetchone():
            raise HTTPException(409,"Choose a new separate incident to correct a link after a submitted repair.")
        if not changed_link and prior.get("suggested_department") != body.department and db.execute(
                "SELECT 1 FROM incident_work WHERE incident_id=? AND status!='new'",(incident,)).fetchone():
            raise HTTPException(409,"Use a coordinated department transfer for active assignments.")
        if not changed_link and (prior.get("suggested_department") != body.department or loc != row["location_id"]
                or body.category != prior.get("category")) and db.execute(
                "SELECT 1 FROM triage_cases WHERE incident_id=? AND id!=?", (incident,cid)).fetchone():
            raise HTTPException(409,"Use a coordinated transfer or unlink this case first.")
        # Free-text reason is staff-supplied; strip contact-like details from the audit.
        reason = body.reason
        secrets = [os.getenv(name) for name in ("TRIVENI_OFFICER_TOKEN","TRIVENI_REVIEWER_TOKEN","TRIVENI_LLM_API_KEY",
                                                 "OPENAI_API_KEY","ANTHROPIC_API_KEY","TRIVENI_DEMO_SECRET")]
        secrets.extend(a.get("token") for a in json.loads(os.getenv("TRIVENI_DESK_ACCOUNTS") or "{}").values())
        for secret in secrets:
            if secret:
                reason = reason.replace(secret, "[redacted]")
        reason = re.sub(r"(?i)bearer\s+\S+|\bsk-[\w-]+|[\w.+-]+@[\w.-]+\.\w+|(?:\+?\d[\s()-]*){8,}", "[redacted]", reason)
        before = {k:prior.get(k) for k in ("category","urgency","suggested_department")}
        after = {"category":body.category,"urgency":body.urgency,"suggested_department":body.department}
        effective = {**prior, **after, "location": loc, "missing_information":[] if loc else ["verified_location"]}
        if body.danger_reassessed and body.urgency!="P1":
            effective["emergency_indicators"]=[]
            db.execute("UPDATE triage_cases SET safety='[]' WHERE id=?",(cid,))
        db.execute("""UPDATE triage_cases SET current=?,incident_id=?,location_id=?,stage='reviewed',reviewed=1,lease=NULL,
                   lease_until=NULL,revision=revision+1 WHERE id=?""",(dump(effective),incident,loc,cid))
        if before["suggested_department"] != body.department:
            from .operations import event
            note = "An officer updated the department routing for this complaint."
            ref = event(db,cid,actor,"department_transferred",note)
            audit(db,cid,"department_transferred",actor,previous={"department":before["suggested_department"]},
                  decision={"department":body.department},evidence_refs=[f"event:{ref}"])
        audit(db,cid,"officer_decision",actor,previous={**before,"incident_id":row["incident_id"],"location":row["location_id"]},
              decision={**after,"incident_id":incident,"location":loc},reason=reason,danger_reassessed=body.danger_reassessed)
        if body.link_action=="reject":
            audit(db,cid,"incident_link_rejected",actor,previous=[c["incident_id"] for c in json.loads(row["candidates"])],
                  decision=incident,reason=reason)
        if changed_link or body.link_action=="reject":
            db.execute("UPDATE triage_cases SET candidates='[]' WHERE id=?",(cid,))
        if changed_link:
            db.execute("UPDATE incident_work SET revision=revision+1 WHERE incident_id=?",(row["incident_id"],))
            # Removing a wrongly linked case can complete the remaining citizens' confirmation quorum.
            former=row["incident_id"]
            members=db.execute("SELECT id FROM triage_cases WHERE incident_id=?",(former,)).fetchall()
            old_work=db.execute("SELECT status,cycle FROM incident_work WHERE incident_id=?",(former,)).fetchone()
            if members and old_work and old_work["status"]=="awaiting_feedback" and not db.execute("""
                SELECT 1 FROM triage_cases c WHERE c.incident_id=? AND NOT EXISTS(
                 SELECT 1 FROM case_feedback f WHERE f.case_id=c.id AND f.incident_id=c.incident_id
                 AND f.cycle=? AND f.outcome='confirmed') LIMIT 1""",(former,old_work["cycle"])).fetchone():
                db.execute("UPDATE incident_work SET status='verified' WHERE incident_id=?",(former,))
                for m in members:
                    audit(db,m["id"],"status_updated","system",entity_type="incident",entity_id=former,
                          previous="awaiting_feedback",decision="verified",reason="All remaining case owners confirmed the repair.")
            audit(db,cid,"incident_unlinked",actor,previous=row["incident_id"],decision=None,reason=reason)
            references=["report:"+cid]
            if siblings:
                match=next((c for c in json.loads(row["candidates"]) if c["incident_id"]==incident),None)
                references=match.get("evidence_refs",references+[match["evidence_ref"]]) if match else references+["report:"+siblings[0]["id"]]
            audit(db,cid,"incident_linked",actor,previous=None,decision=incident,reason=reason,evidence_refs=references)
        db.execute("INSERT OR IGNORE INTO incident_work(incident_id) VALUES(?)",(incident,))
        db.execute("UPDATE incident_work SET first_review=COALESCE(first_review,?),revision=revision+1 WHERE incident_id=?",
                   (time.time(),incident))
        return present(row_for(db,cid), internal=True)


@router.post("/officer/cases/{cid}/approve-example/{seq}")
def approve(cid: str, seq: int, authorization: str = Header(default="")):
    staff(authorization, reviewer=True)
    with connection(True) as db:
        row = row_for(db,cid)
        last = db.execute("SELECT * FROM triage_log WHERE case_id=? AND action='officer_decision' ORDER BY seq DESC LIMIT 1",
                          (cid,)).fetchone()
        if not last or last["seq"] != seq or (last["actor"] != "officer" and not last["actor"].startswith("desk/")):
            raise HTTPException(409,"Select the latest decision by a separate officer.")
        record = json.loads(last["payload"])
        decision = record["decision"]
        if decision == record["previous"]:
            raise HTTPException(422,"A routing example requires a documented change.")
        if not decision["suggested_department"]:
            raise HTTPException(422,"An approved routing example needs a verified jurisdiction and a desk.")
        example = dict(category=decision["category"],department=decision["suggested_department"],
                       location_id=row["location_id"],assets=sorted(features(row["text"],ASSETS)))
        if db.execute("INSERT OR IGNORE INTO triage_examples VALUES(?,?,?)",(seq,time.time(),dump(example))).rowcount:
            audit(db,cid,"example_approved","reviewer",decision_seq=seq,decision="approved",reason_ref=f"decision:{seq}")
        return example


@router.get("/officer/examples")
def examples(authorization: str = Header(default="")):
    staff(authorization, reviewer=True)
    with connection() as db:
        return [dict(decision_seq=r[0], **json.loads(r[1])) for r in db.execute(
            """SELECT x.decision_seq,x.value FROM triage_examples x JOIN triage_log l ON l.seq=x.decision_seq
               WHERE NOT EXISTS (SELECT 1 FROM triage_log newer WHERE newer.case_id=l.case_id
                  AND newer.action='officer_decision' AND newer.seq>l.seq) ORDER BY x.decision_seq""")]
