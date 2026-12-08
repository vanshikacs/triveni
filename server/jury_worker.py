"""Apply exactly one fixed jury action using the production domain functions in a private database."""
import asyncio
import hashlib
import hmac
import json
import os
import sqlite3
import sys
from contextlib import closing
from uuid import NAMESPACE_URL,uuid5
from . import cases, coordination as relay, operations as ops, governance as gov
from . import accounts, communications, contributions, oversight, performance
from datetime import datetime, timezone
from .datasets import database_path
from .demo import seed,receipt_for


async def step(scenario,n,key):
    def secret(label):
        return hmac.new(key.encode(),label.encode(),hashlib.sha256).hexdigest()
    officer="Bearer "+secret("officer")
    admin="Bearer "+secret("admin")
    os.environ.update(TRIVENI_OFFICER_TOKEN=officer[7:],TRIVENI_REVIEWER_TOKEN=admin[7:],TRIVENI_DEMO_SECRET=secret("seed"),
      TRIVENI_DESK_ACCOUNTS=json.dumps({"med":{"department":"TRV-health","token":secret("med")}}))
    cases.initialize()
    rid=uuid5(NAMESPACE_URL,key+scenario)
    cid="TC-"+rid.hex
    token=secret("owner")
    if scenario=="pipeline":
        t=receipt_for("D-001")
        cid="TC-"+t["request_id"].replace("-","")
        token=t["token"]
    def case():return cases.get_case(cid,token)
    def detail():return ops.timeline(cid,"",token)
    def act(action,note,**kw):
        return ops.transition(cid,ops.Action(action=action,revision=detail()["work"]["revision"],note=note,**kw),officer)
    def correct(category,desk,reason):
        cases.correct(cid,cases.Correction(revision=case()["revision"],category=category,urgency="P3",department=desk,reason=reason),officer)
    def resolve():
        ev=ops.upload(cid,ops.Evidence(caption="Synthetic field inspection and repair proof."),officer,"")
        act("resolve","Crew submitted repair evidence for citizen verification.",evidence_id=ev["id"])
    if scenario=="channels":
        from .janvaani import conversation
        reply=await conversation("telephone","exercise",key,["A streetlight is broken near the library.","1","2"][n],str(n))
        return dict(case_id=reply["case_id"],messages=[reply["reply"]],cases=int(bool(reply["case_id"])),
                    incidents=int(bool(reply["case_id"])),events=[reply["state"]],status=reply["state"])
    exercise_account=accounts.Credentials(alias="fictional_contributor",password=secret("jury-password"))
    regional=scenario=="recognition"
    def message(channel,note,as_staff=False):
        return communications.write(cid,communications.Post(channel=channel,note=note),officer if as_staff else "", "" if as_staff else token)
    if n==0:
        if scenario=="pipeline":
            await seed()
        else:
            text={"splitting":"Road is broken; water pipe is leaking; streetlight is not working.","inspection":"A pipe leaks at the library gate.","civic":"सड़क में गहरा गड्ढा है।","emergency":"Road accident. A passenger is unconscious and bleeding heavily.",
                  "correction":"A streetlight is broken at the library.","recognition":"हमनी के गाँव में तीन दिन से पानी नइखे आवत।"}[scenario]
            location="village-165576" if regional else "municipal_corporation-249234"
            body=cases.Intake(request_id=rid,text=text,location_id=location)
            if regional:await cases.preview(body,token)
            cases.receive(body,token)
            await cases.process(cid,token,"",only_received=True)
            if regional:
                accounts.register(exercise_account)
                accounts.connect(cid,"Bearer "+accounts.login(exercise_account)["token"],token)
                previous=uuid5(NAMESPACE_URL,key+"independent-leak")
                cases.receive(cases.Intake(request_id=previous,text="The pipe leaks at a different library connection.",location_id=location),secret("second-owner"))
                await cases.process("TC-"+previous.hex,secret("second-owner"),"")
            if scenario=="inspection":
                second=uuid5(NAMESPACE_URL,key+"second")
                cases.receive(cases.Intake(request_id=second,text="A water pipe is leaking near the market.",location_id="municipal_corporation-249234"),token)
                await cases.process("TC-"+second.hex,token,"")
    elif scenario=="splitting":
        child=next(r for r in detail()["children"] if r["category"]=="water")
        ops.transition(child["id"],ops.Action(action="assign",revision=0,note="Water ticket accepted independently.",assignee="Water repair team"),officer)
    elif scenario=="inspection":
        from datetime import date
        today=date.today();q=f"{today.year}-Q{(today.month-1)//3+1}"
        report=oversight.inspections(q,admin)
        if n==1:oversight.assign(oversight.Assignment(quarter=q,case_id=report["recurrence"][0]["case_id"],reason="Inspect the two separately reported leaks."),admin)
        else:oversight.findings(report["assignments"][0]["id"],oversight.Finding(revision=0,findings="Exercise inspection found worn joints.",follow_up="Verify the replacements next quarter."),admin)
    elif scenario=="pipeline":
        if n==1:act("assign","One work order for the reviewed twelve-case pipe incident.",assignee="Demo water crew")
        else:act("progress","The crew inspected the common pipe. The library job remains separate.")
    elif scenario=="emergency":
        if n==1:
            room=relay.join(cid,"",token)
            relay.room_action(cid,room["room"],relay.RoomAction(action="message",note="The passenger is not responding."),"",token,room["token"])
        elif n==2:
            relay.request_help(cid,relay.Assistance(department="TRV-health",reason="Request an internal medical desk review."),officer)
        elif n==3:
            invitation=relay.assistance_queue("Bearer "+secret("med"))[0]
            relay.review_help(invitation["id"],relay.Reply(state="acknowledged",reason="Demo medical desk accepts the consultation."),"Bearer "+secret("med"))
        else:
            room=relay.join(cid,"Bearer "+secret("med"),"")
            relay.room_action(cid,room["room"],relay.RoomAction(action="handover",note="Reviewed the original observation. Official dispatch is unconfirmed."),"Bearer "+secret("med"),"",room["token"])
    elif scenario=="correction":
        if n==1:correct("power","TRV-power","Synthetic review deliberately selected the supply desk.")
        elif n==2:correct("streetlight","TRV-lighting","Field evidence identifies the streetlight fixture.")
        else:
            seq=next(e["seq"] for e in reversed(cases.history(cid,officer)) if e["action"]=="officer_decision")
            cases.approve(cid,seq,admin)
    else:
        if n==1:
            act("assign","Internal repair assignment accepted.",assignee="Demo repair crew")
            if regional:
                message("official","The village desk has acknowledged your report. Which tap lost supply?",True)
                message("private","The public tap beside the blue gate has stopped running.")
                ops.upload(cid,ops.Evidence(caption="Citizen supplied the blue gate asset marker."),"",token)
        elif n==2:
            act("progress","Crew verified the reported site and began work.")
            if regional:message("official","The crew inspected the blue-gate connection and started repairs.",True)
        elif n==3:resolve()
        elif n==4:ops.feedback(cid,ops.Feedback(cycle=1,outcome="confirmed",rating=5,note="The repair is complete."),token)
        elif n==5:
            ev=next(e for e in detail()["evidence"] if e["actor"]=="citizen")
            ops.recognize(cid,ops.Recognition(evidence_id=ev["id"],reason="The asset marker helped the field crew."),admin)
            ops.recognition_consent(cid,ops.Consent(public=True),token)
            contributions.rate_contribution(cid,contributions.QualityReview(cycle=1,revision=0,usefulness=4,
                accuracy=3,assistance=4,participation=4,reason="Exercise reviewer verified the site, helpful clarification and repair confirmation."),admin)
    state=gov.state(admin)
    history=cases.history(cid,officer)
    ticket=detail()
    outcomes={}
    if regional:
        today=datetime.now(timezone.utc)
        q=f"{today.year}-Q{(today.month-1)//3+1}"
        inspection=oversight.inspections(q,admin)
        thread=communications.messages(cid,"",token)["channels"]
        with cases.connection() as db:
            quality=contributions.quality_profile(db,exercise_account.alias)
        outcomes=dict(area=cases.locations()[case()["location_id"]]["name"],quality=quality["score"],reviewed=quality["count"],minimum=quality["minimum"],
            recurring=len(inspection["recurrence"]),peer_groups=len(performance.scorecards(category="water")["groups"]),
            correspondence=[m["note"] for m in sorted(thread["official"]+thread["private"],key=lambda m:m["id"])])
    return dict(**outcomes,case_id=cid,incident_id=case()["incident_id"],cases=state["complaints"],incidents=state["incidents"],
       assessment=case()["current"],original=next(r["original"] for r in cases.queue(officer) if r["id"]==cid),
       status=ticket["work"]["status"],department=case()["current"]["suggested_department"],owner=ticket["work"]["assignee"],
       recognition=ticket["recognition"],performance=state["performance"],events=[e["action"] for e in history[-8:]],
       messages=([c["category"]+" · "+str(c["department"])+" · "+c["status"] for c in ticket.get("children",[])] if scenario=="splitting" else [e["note"] for e in ticket["timeline"][-3:]]),linked=[len(g["cases"]) for g in gov.incidents(officer)])

if __name__=="__main__":
    result=asyncio.run(step(*json.load(sys.stdin)))
    with closing(sqlite3.connect(database_path())) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    print(json.dumps(result,ensure_ascii=True))
