"""Featured incidents for the isolated jury workspace."""
import os
import json
import base64
import time
from pathlib import Path
from contextlib import nullcontext
from unittest.mock import patch
from uuid import NAMESPACE_URL,uuid5
from . import accounts,briefs,cases,communications,contributions,coordination,operations
from .demo import receipt_for

CITY="municipal_corporation-249234"
SCENES=(
    ("water","Broken water pipeline","सवेरे से डाकघर के पीछे नीले फाटक पर पानी की मुख्य पाइप फटी है। नल खोला तो बस हवा निकली।","hi","water","TRV-water-urban","P2","Blue gate, Gomti Nagar",26.851,81.001),
    ("power","Damaged electricity pole","चबूतरा लगे आवाज आवत है, मोटर क है कि खंभा क, हमका समझ नाहीं परत। खंभा टेढ़ होइ गवा, तार लटकत है। चिनगारी है कि नाहीं पता नाहीं।","awa","power","TRV-power","P2","School lane, Aliganj",26.891,80.931),
    ("road","Dangerous pothole","नहर के मोड़ पर सरकारी सड़क के किनारा कट गइल बा। सवारी उतरत बेरा पैर गड्ढा में पड़ेला।","bho","road","TRV-roads","P2","Bridge lane, Chinhat",26.88,81.05),
    ("sanitation","Uncollected residential waste","कूड़ा फिर उसी मोड़ पर जमा है। चार दिन से गाड़ी नहीं आई। कृपया इस जगह की सफाई कराएं।","hi","sanitation","TRV-sanitation","P3","Garden lane, Indira Nagar",26.886,80.996),
    ("traffic","Collision obstructing traffic","A collision is blocking the exercise junction. Someone may be injured. The witness cannot confirm their condition.","en","police","TRV-police","P1","Market junction",26.847,80.947),
)

async def seed_five(citizen,admin):
    if (os.getenv("TRIVENI_DEMO_MODE")!="1" or os.getenv("RAILWAY_ENVIRONMENT_ID")
        or os.getenv("TRIVENI_SMTP_HOST") or os.getenv("TRIVENI_WHATSAPP_MODE") in {"sandbox","production"}):
        raise RuntimeError("Seed the five cases through the isolated jury launcher.")
    featured=[]
    for slug,title,text,lang,category,dept,priority,landmark,lat,lon in SCENES:
        ticket=receipt_for("D-001" if slug=="water" else "featured-"+slug)
        cid="TC-"+ticket["request_id"].replace("-","")
        featured.append(dict(slug=slug,title=title,**ticket))
        with cases.connection() as db:
            if db.execute("SELECT 1 FROM demo_showcase WHERE case_id=?",(cid,)).fetchone():continue
        location=f"Fictional {landmark}, Lucknow GPS {lat}, {lon} (reported accuracy ±15 m)"
        if slug=="water":
            record=cases.get_case(cid,ticket["token"])
        else:
            # Historical intake goes through the same receipt and assessment operations.
            with patch("time.time",return_value=time.time()-5*86400) if slug=="road" else nullcontext():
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
            action("accept","The water desk acknowledged the interruption.")
            action("progress","The team inspected the joint. A replacement section is pending.")
        elif slug=="power":
            action("clarify","क्या तार से अभी चिंगारी या धुआँ दिख रहा है? तत्काल खतरा हो तो 112 पर कॉल करें।")
        elif slug=="road":
            photo=Path(__file__).resolve().parents[1]/"data"/"jury-road-sample.jpg"
            operations.upload(cid,operations.Evidence(caption="Illustrative public-domain road photo (Uncl3dad, Wikimedia Commons). The fictional reporter describes a similar pothole in Chinhat.",image=base64.b64encode(photo.read_bytes()).decode()),"",ticket["token"])
            action("assign","Roads desk assigned the pothole inspection.",assignee="exercise-road-inspector")
            from .notifications import reminders
            reminders()
            action("escalate","The demonstration repair deadline passed. The roads supervisor must review the open inspection.")
        elif slug=="sanitation":
            action("accept","Sanitation desk accepted the collection request.")
            action("progress","The crew inspected the collection point.")
            proof=operations.upload(cid,operations.Evidence(caption="Exercise field record confirms residential waste was collected."),admin,"")
            action("resolve","Clearance evidence submitted for resident verification.",evidence_id=proof["id"])
            operations.feedback(cid,operations.Feedback(cycle=1,outcome="confirmed",rating=5,note="हमनी के गली साफ हो गइल बा।"),ticket["token"])
            contributions.rate_contribution(cid,contributions.QualityReview(cycle=1,revision=0,usefulness=4,accuracy=4,assistance=3,participation=4,reason="Resident identified the collection point and verified the recorded clearance."),admin)
        else:
            action("escalate","Critical human review requested. Injury is unconfirmed. Call 112 in immediate danger.")
            request=coordination.request_help(cid,coordination.Assistance(department="TRV-health",required=True,reason="Medical desk asked to clarify possible injury; no response dispatch is recorded."),admin)
            medical="Bearer "+json.loads(os.environ["TRIVENI_DESK_ACCOUNTS"])["exercise_medical"]["token"]
            coordination.review_help(request["id"],coordination.Reply(state="acknowledged",reason="The exercise medical desk accepts responsibility for clarifying the reported injury."),medical)
            communications.write(cid,communications.Post(channel="official",note="Medical desk: injury remains unconfirmed. Please update the consultation when the witness replies."),medical,"")
        update={"water":"Replacement joint pending after inspection.","power":"Human assessment requested for the leaning pole.","road":"Roads desk assigned an inspection.","sanitation":"Resident confirmed the collection point is clear.","traffic":"Police desk requested a medical consultation."}[slug]
        for channel,note,header,token in [("official","Exercise update · "+update,admin,""),("private","I can confirm the exercise landmark shown on my receipt.","",ticket["token"])]:
            communications.write(cid,communications.Post(request_id=uuid5(NAMESPACE_URL,cid+note),channel=channel,note=note),header,token)
        with cases.connection(True) as db:
            briefs.capture(db,cid)
            db.execute("INSERT INTO demo_showcase(slug,title,case_id) VALUES(?,?,?) ON CONFLICT(slug) DO UPDATE SET title=excluded.title,case_id=excluded.case_id",(slug,title,cid))
    return featured
