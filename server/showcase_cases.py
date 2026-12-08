"""Featured incidents for the isolated jury workspace."""
import os
from uuid import NAMESPACE_URL,uuid5
from . import accounts,briefs,cases,communications,contributions,coordination,operations
from .demo import receipt_for

CITY="municipal_corporation-249234"
SCENES=(
    ("water","Broken water pipeline","हमरे मोहल्ले मा पाइप फूट गवा अहै। तीन दिन ते घरन मा पानी नाहीं आवत।","awa","water","TRV-water-urban","P2","Blue gate",26.851,80.951),
    ("power","Damaged electricity pole","आँधी के बाद खंभा झुक गया है। तार लटक रहा है। चिंगारी दिखी या नहीं यह स्पष्ट नहीं है।","hi","power","TRV-power","P2","School lane",26.891,80.931),
    ("road","Dangerous pothole","Flyover ke neeche gehra pothole hai. Traffic roz jam hota hai.","hinglish","road","TRV-roads","P2","Bridge lane",26.861,81.011),
    ("sanitation","Uncollected residential waste","हमनी के टोला में चार दिन से कूड़ा उठे नइखे आइल। घर के सामने गंदगी जमा बा।","bho","sanitation","TRV-sanitation","P3","Garden lane",26.831,80.911),
    ("traffic","Collision obstructing traffic","A collision is blocking the exercise junction. Someone may be injured. The witness cannot confirm their condition.","en","police","TRV-police","P1","Market junction",26.847,80.947),
)

async def seed_five(citizen,admin):
    if (os.getenv("TRIVENI_DEMO_MODE")!="1" or os.getenv("RAILWAY_ENVIRONMENT_ID")
        or os.getenv("TRIVENI_SMTP_HOST") or os.getenv("TRIVENI_WHATSAPP_MODE") in {"sandbox","production"}):
        raise RuntimeError("Seed the five cases through the isolated jury launcher.")
    featured=[]
    for slug,title,text,lang,category,dept,priority,landmark,lat,lon in SCENES:
        ticket=receipt_for("featured-"+slug)
        cid="TC-"+ticket["request_id"].replace("-","")
        featured.append(dict(slug=slug,title=title,**ticket))
        with cases.connection() as db:
            if db.execute("SELECT 1 FROM demo_showcase WHERE case_id=?",(cid,)).fetchone():continue
        location=f"Fictional {landmark}, Lucknow GPS {lat}, {lon} (reported accuracy ±15 m)"
        cases.receive(cases.Intake(request_id=ticket["request_id"],text=text,preferred_language=lang,location_id=CITY,location=location),ticket["token"])
        record=await cases.process(cid,ticket["token"],"",only_received=True)
        urgency="P1" if record["current"]["urgency"]=="P1" else priority
        cases.correct(cid,cases.Correction(revision=record["revision"],category=category,urgency=urgency,department=dept,
            reason="Exercise supervisor verified the reported asset, municipal area and responsible desk."),admin)
        accounts.connect(cid,citizen,ticket["token"])
        def action(kind,note,**extra):
            with cases.connection() as db:rev=operations.work(db,cases.row_for(db,cid)["incident_id"])["revision"]
            operations.transition(cid,operations.Action(action=kind,note=note,revision=rev,**extra),admin)
        if slug=="water":
            dup=receipt_for("featured-water-second-report")
            other=cases.receive(cases.Intake(request_id=dup["request_id"],text="दूसरे घर से भी उसी नीले गेट के पास फूटा पाइप दिख रहा है।",location_id=CITY,location=location),dup["token"])
            other=await cases.process(other["id"],dup["token"],"",only_received=True)
            cases.correct(other["id"],cases.Correction(revision=other["revision"],category=category,urgency=other["current"]["urgency"],department=dept,
                incident_id=record["incident_id"],reason="Reviewed matching pipe, blue gate and timing in the two exercise reports."),admin)
            action("accept","The water desk acknowledged the interruption.")
            action("progress","The team inspected the joint. A replacement section is pending.")
            with cases.connection(True) as db:
                db.execute("INSERT OR IGNORE INTO wa_jobs(handle,case_id,event,dedup,created,state) VALUES('fictional-water',?,'status_updated',?,unixepoch(),'simulation_only')",(cid,"featured-wa/"+cid))
        elif slug=="power":
            action("clarify","क्या तार से अभी चिंगारी या धुआँ दिख रहा है? तत्काल खतरा हो तो 112 पर कॉल करें।")
        elif slug=="road":
            action("assign","Roads desk assigned the pothole inspection.",assignee="exercise-road-inspector")
        elif slug=="sanitation":
            action("accept","Sanitation desk accepted the collection request.")
            action("progress","The crew inspected the collection point.")
            proof=operations.upload(cid,operations.Evidence(caption="Exercise field record confirms residential waste was collected."),admin,"")
            action("resolve","Clearance evidence submitted for resident verification.",evidence_id=proof["id"])
            operations.feedback(cid,operations.Feedback(cycle=1,outcome="confirmed",rating=5,note="हमनी के गली साफ हो गइल बा।"),ticket["token"])
            contributions.rate_contribution(cid,contributions.QualityReview(cycle=1,revision=0,usefulness=4,accuracy=4,assistance=3,participation=4,reason="Resident identified the collection point and verified the recorded clearance."),admin)
        else:
            action("escalate","Critical human review requested. Injury is unconfirmed. Call 112 in immediate danger.")
            coordination.request_help(cid,coordination.Assistance(department="TRV-health",required=True,reason="Medical desk asked to clarify possible injury; no response dispatch is recorded."),admin)
        update={"water":"Replacement joint pending after inspection.","power":"Human assessment requested for the leaning pole.","road":"Roads desk assigned an inspection.","sanitation":"Resident confirmed the collection point is clear.","traffic":"Police desk requested a medical consultation."}[slug]
        for channel,note,header,token in [("official","Exercise update · "+update,admin,""),("private","I can confirm the exercise landmark shown on my receipt.","",ticket["token"])]:
            communications.write(cid,communications.Post(request_id=uuid5(NAMESPACE_URL,cid+note),channel=channel,note=note),header,token)
        with cases.connection(True) as db:
            briefs.capture(db,cid)
            db.execute("INSERT INTO demo_showcase VALUES(?,?,?)",(slug,title,cid))
    return featured
