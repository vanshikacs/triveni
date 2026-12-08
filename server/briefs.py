"""Versioned department briefs. The email attachment contains only structured case metadata."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from fastapi import APIRouter, Header, HTTPException, Response
from .cases import connection, row_for, scoped, staff
from .operations import DESKS, work
from .intelligence import locations
from .observations import pin, duration

router=APIRouter(prefix="/api/officer/cases")
IST=timezone(timedelta(hours=5,minutes=30))
def stamp(t):return datetime.fromtimestamp(t,IST).strftime("%d %b %Y, %H:%M IST")

def capture(db,cid):
    row=row_for(db,cid)
    d=json.loads(row["current"] or "{}")
    desk=d.get("suggested_department")
    if not desk:return None
    w=work(db,row["incident_id"])
    policies=DESKS.get(desk,{})
    extra=[r[0] for r in db.execute("SELECT department FROM assistance WHERE incident_id=? AND state IN ('requested','acknowledged')",(row["incident_id"],))]
    delay=policies.get("demo_first_review_hours")
    point=pin(row["location_label"])
    data={"Case":cid,"Incident":row["incident_id"],"Received":stamp(row["received"]),
          "Issue":d.get("category"),"Severity":d.get("urgency"),"Current status":w["status"],
          "Primary desk":policies.get("name",desk),"Supporting desks":", ".join(DESKS.get(v,{}).get("name",v) for v in extra) or "None recorded",
          "Administrative area":locations().get(row["location_id"],{}).get("name") or "Awaiting confirmation",
          "First review target (demonstration)":stamp(row["received"]+delay*3600) if delay is not None else "Unavailable",
          "Evidence items":db.execute("SELECT count(*) FROM case_evidence WHERE case_id=?",(cid,)).fetchone()[0],
          "Next action":{"verified":"Review the recorded outcome if disputed.","awaiting_feedback":"Await citizen confirmation or dispute.","in_progress":"Record field evidence."}.get(w["status"],"Review the case and record the next desk action."),
          "Reported coordinates":f'{point["lat"]}, {point["lon"]}; accuracy {point["accuracy_m"]} m' if point and point["accuracy_m"] is not None else "Reported pin; accuracy unavailable" if point else "No pin supplied",
          "Original report":row["text"],"Assessment summary":d.get("summary") or "Awaiting assessment",
          "Severity evidence":", ".join(d.get("emergency_indicators") or []) or "Routine or uncertain indicators; officer review available",
          "Citizen-reported evidence":" · ".join(d.get("evidence") or []) or "See original report",
          "Missing or uncertain":" · ".join((d.get("missing_information") or [])+(d.get("uncertainty") or [])) or "None recorded by assessment"}
    from .cases import read_answers
    answers=read_answers(db,cid)
    review=db.execute("SELECT state FROM verification_reviews WHERE case_id=? ORDER BY id DESC LIMIT 1",(cid,)).fetchone()
    data["Verification status"]=review[0].replace("_"," ") if review else "Awaiting verification"
    data["Reported duration"]=duration(" ".join([row["text"],*(a.value for a in answers)])) or "Unknown"
    if point and point["accuracy_m"] is None:data["Reported coordinates"]=f'{point["lat"]}, {point["lon"]} (accuracy unavailable)'

    serialized=json.dumps(data,ensure_ascii=False,sort_keys=True)
    fp=sha256(serialized.encode()).hexdigest()
    old=db.execute("SELECT * FROM incident_briefs WHERE case_id=? ORDER BY version DESC LIMIT 1",(cid,)).fetchone()
    if old and old["fingerprint"]==fp:return old
    db.execute("INSERT INTO incident_briefs(case_id,version,fingerprint,created,snapshot) VALUES(?,?,?,unixepoch(),?)",(cid,old["version"]+1 if old else 1,fp,serialized))
    return db.execute("SELECT * FROM incident_briefs WHERE id=last_insert_rowid()").fetchone()

def render(row, minimized=False):
    from fpdf import FPDF
    pdf=FPDF();pdf.set_title("TRIVENI AI incident brief");pdf.set_auto_page_break(True,16)
    for name in ("latin","devanagari"):pdf.add_font(name,fname=str(Path(__file__).parent/"fonts"/f"Mukta-{name}.ttf"))
    pdf.set_fallback_fonts(["devanagari"]);pdf.set_text_shaping(True);pdf.add_page()
    pdf.set_font("latin",size=21);pdf.set_text_color(128,0,32)
    pdf.multi_cell(0,12,"TRIVENI AI   /   Incident brief",new_x="LMARGIN")
    pdf.set_font_size(11);pdf.multi_cell(0,7,f"Version {row['version']}   /   {stamp(row['created'])}",new_x="LMARGIN")
    fields=json.loads(row["snapshot"])
    keys=["Case","Incident","Received","Issue","Severity","Primary desk","Supporting desks","Current status","Administrative area","First review target (demonstration)","Evidence items","Next action"]
    if not minimized:keys+=["Original report","Assessment summary","Severity evidence","Citizen-reported evidence","Missing or uncertain","Reported coordinates","Reported duration","Verification status"]
    origin=os.getenv("TRIVENI_PUBLIC_ORIGIN","").rstrip("/")
    if origin.startswith("https://"):keys.append("Authorized workspace");fields["Authorized workspace"]=origin+"/#desk/"+row["case_id"]
    for key in keys:
        pdf.set_text_color(112,20,45);pdf.set_font_size(10);pdf.multi_cell(0,5,key,new_x="LMARGIN")
        pdf.set_text_color(36,33,35);pdf.set_font_size(12)
        pdf.multi_cell(0,6,str(fields[key] if fields.get(key) is not None else "Awaiting review").replace("\x00",""),new_x="LMARGIN");pdf.ln(1)
    return bytes(pdf.output())

@router.get("/{cid}/briefs")
def versions(cid:str,authorization:str=Header(default="")):
    with connection(True) as db:
        scoped(staff(authorization),row_for(db,cid));capture(db,cid)
        return [dict(r) for r in db.execute("SELECT version,created FROM incident_briefs WHERE case_id=? ORDER BY version DESC",(cid,))]

@router.get("/{cid}/briefs/{version}")
def download(cid:str,version:int,authorization:str=Header(default="")):
    with connection() as db:
        scoped(staff(authorization),row_for(db,cid))
        row=db.execute("SELECT * FROM incident_briefs WHERE case_id=? AND version=?",(cid,version)).fetchone()
    if not row:raise HTTPException(404,"Brief unavailable.")
    content=row["pdf"] or render(row)
    if not row["pdf"]:
        with connection(True) as db:db.execute("UPDATE incident_briefs SET pdf=? WHERE id=?",(content,row["id"]))
    return Response(content,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="{cid}-v{version}.pdf"'})

