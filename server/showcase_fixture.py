"""Seed a new, private recording workspace using ordinary casework and review operations."""
from datetime import datetime, timezone
import os
import time
from unittest.mock import patch
from . import accounts, cases, communications, contributions, operations, oversight
from .demo import receipt_for, seed as pipeline_seed

SITES=("village-165576","village-165613","village-165654","village-165655")
REPORTS={"water":"The village water pipe leaks", "power":"Electricity supply is interrupted",
         "road":"The road has a deep pothole", "sanitation":"Garbage has not been collected"}
NAMES=("Sakhi Indigo","Sakhi Neem","Sakhi Lotus","Sakhi Amber","Sakhi Banyan","Sakhi River")

async def populate(password):
    admin="Bearer "+os.environ["TRIVENI_REVIEWER_TOKEN"]
    await pipeline_seed(blue_gate_location="Fictional blue gate, Gomti Nagar, Lucknow GPS 26.851, 81.001 (reported accuracy ±15 m)")
    people=[]
    for i,name in enumerate(NAMES):
        login=accounts.Credentials(alias=f"jury_reporter_{i}",password=password)
        accounts.register(login)
        session="Bearer "+accounts.login(login)["token"]
        accounts.save_preferences(accounts.Preferences(display_name=name,public_ranking=True,district="district-129"),session)
        people.append(session)
    async def report(code,text,site,person,landmark=""):
        ticket=receipt_for(code);cid="TC-"+ticket["request_id"].replace("-","")
        body=cases.Intake(request_id=ticket["request_id"],text=text,location_id=site,location=landmark)
        cases.receive(body,ticket["token"])
        await cases.process(cid,ticket["token"],"",only_received=True)
        accounts.connect(cid,people[person],ticket["token"])
        return cid,ticket
    def action(cid,kind,note,**fields):
        with cases.connection() as db:
            revision=operations.work(db,cases.row_for(db,cid)["incident_id"])["revision"]
        return operations.transition(cid,operations.Action(action=kind,note=note,revision=revision,**fields),admin)
    actual=time.time()
    for group,(category,description) in enumerate(REPORTS.items()):
        for site_index,site in enumerate(SITES):
            for index in range(6):
                person=(index+site_index+group)%len(people)
                code=f"showcase-{category}-{site}-{index}"
                start=actual-(3+index*2+group)*86400-site_index*900
                with patch("time.time",return_value=start):
                    cid,ticket=await report(code,description+f" at fictional service point {index+1}.",site,person)
                with patch("time.time",return_value=start+3600*(1+site_index*4)):
                    action(cid,"accept","Exercise desk acknowledged this service point.")
                    action(cid,"progress","Field crew inspected the reported asset.")
                with patch("time.time",return_value=start+3600*(17+site_index*6+index)):
                    proof=operations.upload(cid,operations.Evidence(caption="Exercise field inspection recorded the completed repair."),admin,"")
                    action(cid,"resolve","Field proof submitted for citizen verification.",evidence_id=proof["id"])
                    operations.feedback(cid,operations.Feedback(cycle=1,outcome="confirmed",rating=max(2,5-site_index//2),note="I checked the fictional repair."),ticket["token"])
                    score=2+person%3
                    contributions.rate_contribution(cid,contributions.QualityReview(cycle=1,revision=0,usefulness=score,
                        accuracy=3+(index%2),assistance=score,participation=4,reason="Exercise reviewer checked the reported site, clarification and verified outcome."),admin)
                    if index==5 and site_index>=2:
                        operations.feedback(cid,operations.Feedback(cycle=1,outcome="disputed",rating=2,note="The same fault returned after repair."),ticket["token"])
    previous=actual-100*86400
    with patch("time.time",return_value=previous):
        past,original=await report("historical-a","The water pipe leaks at the school boundary.",SITES[0],1)
        reviewed=cases.get_case(past,original["token"])
        cases.correct(past,cases.Correction(revision=reviewed["revision"],category="water",urgency="P3",department="TRV-water-rural",
            reason="The field inspection identified the pipe as the affected asset. The school describes the location."),admin)
        second,receipt=await report("historical-b","Water supply has stopped at the village library. The main and second taps are at GPS 26.6100, 81.3400 and GPS 26.6101, 81.3401.",SITES[0],2)
        oversight.review(past,oversight.Review(previous=0,state="genuine",reason="The field check confirmed the damaged connection."),admin,"")
        previous_review=0
        for state,reason in [
            ("needs_verification","Two positions were supplied for one report. Clarify which service points they describe."),
            ("appealed","Both fictional taps use the same library connection. Please check the field record."),
            ("genuine","The exercise inspection confirmed both taps on the same connection. The report is genuine.")
        ]:
            reviewed=oversight.review(second,oversight.Review(previous=previous_review,state=state,reason=reason),
                "" if state=="appealed" else admin,receipt["token"] if state=="appealed" else "")
            previous_review=reviewed["reviews"][-1]["id"]
        day=datetime.fromtimestamp(previous,timezone.utc);quarter=f"{day.year}-Q{(day.month-1)//3+1}"
        candidate=next(r for r in oversight.inspections(quarter,admin)["recurrence"] if r["location_id"]==SITES[0])
        assignment=oversight.assign(oversight.Assignment(quarter=quarter,case_id=candidate["case_id"],reason="Inspect two independent water service failures."),admin)
        oversight.findings(assignment["id"],oversight.Finding(revision=0,findings="Fictional inspection documented worn joints at the school connection.",follow_up="Inspect replacement joints in the next service period."),admin)
    cid,active=await report("recording-repair","हमनी के गाँव में तीन दिन से पानी नइखे आवत।",SITES[0],0,
        "Fictional village service point GPS 26.61, 81.34 (reported accuracy ±15 m)")
    communications.write(cid,communications.Post(channel="private",note="The affected tap is beside the exercise blue gate."),"",active["token"])
    _,multi=await report("recording-split","The road is broken; the water pipe leaks; the streetlight is not working.",SITES[0],0)
    # Public map uses fixed 0.02-degree cells with at least three distinct routine incidents.
    # Coordinates and sites below are independently labelled fictional exercise locations.
    for group,(lat,lon) in enumerate(((26.851,80.951),(26.891,80.931),(26.861,81.011),(26.831,80.911))):
        for index,(issue,description) in enumerate(tuple(REPORTS.items())[:3+(group%2)]):
            await report(f"map-{group}-{issue}",description+f" at exercise marker {group+1}-{index+1}.",
                         "municipal_corporation-249234",index+1,
                         f"Fictional exercise site {group+1}, GPS {lat+index*.0004:.4f}, {lon+index*.0004:.4f}")
    # A separate, earlier clearance at the same site makes the returning waste inspectable.
    with patch("time.time",return_value=actual-14*86400):
        older,receipt=await report("garden-lane-previous","Garbage is accumulating again at the garden lane collection point.",
            "municipal_corporation-249234",2,"Fictional Garden lane, Indira Nagar, Lucknow GPS 26.886, 80.996")
        action(older,"accept","The sanitation desk acknowledged the earlier accumulation.")
        proof=operations.upload(older,operations.Evidence(caption="Exercise inspection recorded the earlier collection."),admin,"")
        action(older,"resolve","Earlier collection completed.",evidence_id=proof["id"])
        operations.feedback(older,operations.Feedback(cycle=1,outcome="confirmed",rating=4,note="The collection point was clear on this visit."),receipt["token"])
    from .showcase_cases import seed_five
    featured=await seed_five(people[0],admin)
    return {"active":active,"multi":multi,"historical_quarter":quarter,"featured":featured}

