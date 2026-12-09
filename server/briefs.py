"""Versioned department briefs with recipient-specific email fields."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
import time
from collections import Counter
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

    events=db.execute("SELECT at,actor,kind,note FROM case_events WHERE case_id=? ORDER BY id DESC LIMIT 30",(cid,)).fetchall()
    log=db.execute("""SELECT at,action FROM triage_log WHERE case_id=? AND action NOT LIKE 'notification_%'
        AND action NOT IN ('whatsapp_delivery','channel_feedback') ORDER BY seq DESC LIMIT 16""",(cid,)).fetchall()
    anchor=max([row["received"],*[e["at"] for e in events],*[e["at"] for e in log]])
    data["Layout version"]=2
    data["Document type"]="Department Incident Progress Report" if w["revision"] or any(e["kind"]=="assistance_requested" for e in events) else "Initial Incident Brief"
    data["Administrative identifier"]=row["location_id"] or "Awaiting confirmation"
    data["Environment"]="Fictional demonstration" if os.getenv("TRIVENI_DEMO_MODE")=="1" else "Department workspace"
    data["Linked reports"]=db.execute("SELECT count(*) FROM triage_cases WHERE incident_id=?",(row["incident_id"],)).fetchone()[0]
    data["As of"]=stamp(anchor)
    data["Elapsed at last activity"]=str(round(max(0,anchor-row["received"])/3600,1))+" hours"
    due=row["received"]+delay*3600 if delay is not None else None
    data["First review status"]=("No configured target" if due is None else "Completed on time" if w["first_review"] and w["first_review"]<=due else "Completed late" if w["first_review"] else "Overdue at last activity" if anchor>due else "Pending at last activity")
    def notes(records):
        return "\n".join(stamp(e["at"])+"  "+e["note"][:360] for e in records[:4]) or "None recorded"
    data["Department updates"]=notes([e for e in events if e["kind"] in {"department_update","status_updated","assignment_accepted","officer_assigned","resolution_submitted"}])
    data["Citizen responses"]=notes([e for e in events if e["actor"]=="citizen" and e["kind"] in {"message","feedback_confirmed","feedback_disputed"}])
    data["Escalations"]=notes([e for e in events if "escalat" in e["kind"]])
    verification=db.execute("SELECT reason FROM verification_reviews WHERE case_id=? AND state='genuine' ORDER BY id DESC LIMIT 1",(cid,)).fetchone()
    data["Officer verification"]=verification[0] if verification else "No verified finding recorded"
    source=db.execute("SELECT original FROM wa_case_sources WHERE case_id=?",(cid,)).fetchone()
    if source:data["Original report"]=source[0]
    data["Clarification answers"]="\n".join(a.key+" — "+a.value for a in answers) or "None recorded"
    tasks=[]
    if w["assignee"]:tasks.append(("Primary desk work",w["status"] in {"verified","awaiting_feedback"}))
    for item in db.execute("SELECT a.department,r.state FROM required_assistance r JOIN assistance a ON a.id=r.request_id WHERE a.incident_id=? ORDER BY a.department",(row["incident_id"],)):
        tasks.append((DESKS.get(item[0],{}).get("name",item[0])+" supporting work",item[1]!="open"))
    data["Department actions"]=f"{sum(completed for _,completed in tasks)} of {len(tasks)} completed" if tasks else "No measurable work items assigned"
    data["Assigned responsibilities"]="\n".join(label+" — "+("completed" if done else "pending") for label,done in tasks) or "Awaiting assignment"
    data["Resolution evidence"]="\n".join(r[0] for r in db.execute("SELECT caption FROM case_evidence WHERE incident_id=? AND cycle=? ORDER BY at DESC LIMIT 4",(row["incident_id"],w["cycle"]))) or "None recorded"
    data["Audit timeline"]="\n".join(stamp(e["at"])+"  "+e["action"].replace("_"," ") for e in reversed(log))
    serialized=json.dumps(data,ensure_ascii=False,sort_keys=True)
    fp=sha256(serialized.encode()).hexdigest()
    old=db.execute("SELECT * FROM incident_briefs WHERE case_id=? ORDER BY version DESC LIMIT 1",(cid,)).fetchone()
    if old and old["fingerprint"]==fp:return old
    db.execute("INSERT INTO incident_briefs(case_id,version,fingerprint,created,snapshot) VALUES(?,?,?,unixepoch(),?)",(cid,old["version"]+1 if old else 1,fp,serialized))
    return db.execute("SELECT * FROM incident_briefs WHERE id=last_insert_rowid()").fetchone()

def render(row, minimized=False, supporting_desk=None, department_email=False):
    fields=json.loads(row["snapshot"])
    title=fields.get("Document type","Initial Incident Brief")
    keys=["Case","Incident","Received","Issue","Severity","Primary desk","Supporting desks","Current status","Administrative area","Administrative identifier","Linked reports","Department actions","Assigned responsibilities","First review target (demonstration)","First review status","Evidence items","Next action"]
    if minimized:
        # Free-text summaries can quote the reporter. Relay structured assessment facts
        # to the test inbox and keep the original wording behind the receipt/desk gate.
        fields["Assessment overview"]=f'{fields.get("Issue","Awaiting classification")} · {fields.get("Severity","Under review")} · {fields.get("Verification status","Awaiting verification")}'
        keys+=["Assessment overview","Elapsed at last activity","Audit timeline"]
    elif department_email:
        keys+=["Assessment summary","Elapsed at last activity","Audit timeline"]
    else:
        keys+=["Elapsed at last activity","Original report","Assessment summary","Severity evidence","Citizen-reported evidence","Officer verification","Missing or uncertain","Reported coordinates","Reported duration","Clarification answers","Verification status","Department updates","Citizen responses","Escalations","Resolution evidence","Audit timeline"]
    origin=(os.getenv("TRIVENI_PUBLIC_ORIGIN") or os.getenv("PUBLIC_BASE_URL") or "").rstrip("/")
    if supporting_desk:
        keys=["Case","Incident","Issue","Severity","Administrative area","Recipient department","Requested action","Current status"]
        fields["Recipient department"]=DESKS.get(supporting_desk,{}).get("name",supporting_desk)
        fields["Requested action"]="Review your assigned consultation and record its outcome in the department workspace."
    if origin.startswith("https://"):
        keys.append("Authorized workspace")
        fields["Authorized workspace"]=origin+("/#desk" if supporting_desk else "/#desk/"+row["case_id"])
    return document(title,[(k,fields[k]) for k in keys if k in fields],row["created"],row["version"],fields.get("Environment","Department workspace"))

def document(title,fields,created,version,environment):
    from fpdf import FPDF
    class Report(FPDF):
        def footer(self):
            self.set_y(-12);self.set_font("latin",size=9);self.set_text_color(88,76,78)
            self.cell(0,6,f"TRIVENI AI  /  Team SheCodes                                  Page {self.page_no()}",align="R")
    pdf=Report();pdf.set_title(title);pdf.set_auto_page_break(True,17)
    for name in ("latin","devanagari"):pdf.add_font(name,fname=str(Path(__file__).parent/"fonts"/f"Mukta-{name}.ttf"))
    pdf.set_fallback_fonts(["devanagari"]);pdf.set_text_shaping(True);pdf.add_page()
    pdf.set_fill_color(128,0,32);pdf.set_text_color(255,255,255)
    pdf.rect(10,10,190,28,"F")
    logo=Path(__file__).resolve().parent.parent/"dist"/"icon-192.png"
    if logo.exists():pdf.image(str(logo),13,14,12,12)
    pdf.set_xy(29,11);pdf.set_font("latin",size=19);pdf.cell(0,10,"TRIVENI AI")
    pdf.set_xy(29,22);pdf.set_font_size(15);pdf.cell(0,10,title)
    pdf.set_xy(10,40);pdf.set_text_color(90,77,80);pdf.set_font_size(10)
    pdf.multi_cell(0,7,f"{environment}   /   Version {version}   /   {stamp(created)}",new_x="LMARGIN")
    fields=dict(fields)
    if title=="Department Incident Progress Report" and "Department actions" in fields:
        import re
        progress=re.fullmatch(r"(\d+) of (\d+) completed",fields["Department actions"])
        if progress and int(progress[2]):
            complete,total=map(int,progress.groups())
            y=pdf.get_y()+2
            pdf.set_fill_color(238,225,222);pdf.rect(10,y,190,3,"F")
            if complete:
                pdf.set_fill_color(128,0,32);pdf.rect(10,y,190*complete/total,3,"F")
            pdf.set_y(y+5);pdf.set_font_size(11)
            pdf.cell(0,7,f"Resolution progress   {complete} of {total} recorded work items completed",new_x="LMARGIN",new_y="NEXT")
    compact=[k for k in ("Issue","Severity","Primary desk","Current status","Linked reports","Evidence items","Assigned incidents","Resolved and verified","Reopened at least once","Overdue awaiting first review") if k in fields]
    for i in range(0,len(compact),2):
        y=pdf.get_y();bottom=y
        for column,key in enumerate(compact[i:i+2]):
            x=10+column*96
            pdf.set_xy(x,y);pdf.set_font_size(10);pdf.set_text_color(128,0,32)
            pdf.cell(91,6,key)
            pdf.set_xy(x,y+6);pdf.set_font_size(12);pdf.set_text_color(38,35,37)
            value=fields.pop(key)
            pdf.multi_cell(91,6,str(value if value is not None else "Awaiting review"),new_x="LMARGIN")
            bottom=max(bottom,pdf.get_y())
        pdf.set_y(bottom+3)
    for key,value in fields.items():
        if pdf.get_y()>pdf.h-36:pdf.add_page()
        pdf.set_font_size(10);pdf.set_text_color(128,0,32);pdf.multi_cell(0,5,key,new_x="LMARGIN")
        pdf.set_font_size(12);pdf.set_text_color(38,35,37)
        pdf.multi_cell(0,6,str(value if value is not None else "Awaiting review").replace("\x00",""),new_x="LMARGIN")
        pdf.ln(2)
    return bytes(pdf.output())

def department_summary(db,rows,department,start,end):
    rows=[r for r in rows if r["department"]==department and start<=r["received"]<end]
    statuses=Counter(r["status"] for r in rows)
    assessed=[r for r in rows if r["review_due"] and (r["first_review"] or r["review_due"]<end)]
    categories=Counter(r["category"] or "Unclassified" for r in rows)
    reopened=confirmed=disputed=0
    for r in rows:
        if db.execute("SELECT 1 FROM triage_log WHERE action='complaint_reopened' AND case_id IN (SELECT id FROM triage_cases WHERE incident_id=?) LIMIT 1",(r["incident_id"],)).fetchone():reopened+=1
        for outcome,count in db.execute("SELECT outcome,count(*) FROM case_feedback WHERE incident_id=? GROUP BY outcome",(r["incident_id"],)):
            if outcome=="confirmed":confirmed+=count
            if outcome=="disputed":disputed+=count
    frequent=[f"{k} ({v})" for k,v in categories.most_common() if v>=2]
    active=sum(statuses[k] for k in ("in_progress","acknowledged","assigned"))
    return {"Department":DESKS[department]["name"],"Reporting period":stamp(start)+" to "+stamp(end)+" (intake cohort; current outcomes)",
            "Assigned incidents":len(rows),"In progress or assigned":active,"Resolved and verified":statuses["verified"],
            "Rejected":statuses["rejected"],"Pending review or completion":len(rows)-active-statuses["verified"]-statuses["rejected"],
            "Reopened at least once":reopened,"Overdue awaiting first review":sum(1 for r in assessed if not r["first_review"]),
            "First review within demonstration SLA":f"{sum(bool(r['first_review'] and r['first_review']<=r['review_due']) for r in assessed)} of {len(assessed)} assessable incidents",
            "Citizen verification outcomes":f"{confirmed} confirmations, {disputed} disputes","Recurring categories":", ".join(frequent) or "None in this cohort",
            "Recommended inspections":"Review separate incidents in "+", ".join(frequent) if frequent else "No repeat-category inspection suggested"}

@router.get("/department-summary")
def summary_pdf(department:str,days:int=30,authorization:str=Header(default="")):
    from .governance import inbox
    from .cases import profile
    actor=staff(authorization)
    if department not in DESKS or not 1<=days<=366:raise HTTPException(422,"Choose a directory department and a period of 1 to 366 days.")
    if actor.startswith("desk/") and profile(actor)!="district_administrator" and department!=actor.split("/")[1]:raise HTTPException(403,"Select your assigned department.")
    now=time.time()
    with connection() as db:fields=department_summary(db,inbox(db,actor),department,now-days*86400,now)
    data=document("Department Performance Summary",fields.items(),now,1,"Fictional demonstration" if os.getenv("TRIVENI_DEMO_MODE")=="1" else "Department workspace")
    return Response(data,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="{department}-{days}days.pdf"',"Cache-Control":"no-store"})

@router.get("/{cid}/briefs")
def versions(cid:str,authorization:str=Header(default="")):
    with connection(True) as db:
        scoped(staff(authorization),row_for(db,cid));capture(db,cid)
        return [dict(r) for r in db.execute("SELECT version,created,json_extract(snapshot,'$.Document type') AS kind FROM incident_briefs WHERE case_id=? ORDER BY version DESC",(cid,))]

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

