"""Exercise the workflow through authenticated HTTP in a disposable database."""
import base64
import asyncio
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image

from server.main import app
from server import cases, demo


class Operations(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        officer,reviewer,dept=(secrets.token_urlsafe(32) for _ in range(3))
        env=patch.dict(os.environ,dict(TRIVENI_DATA_DB=str(Path(tmp.name)/"ops.db"),
                 TRIVENI_OFFICER_TOKEN=officer,TRIVENI_REVIEWER_TOKEN=reviewer,
                 TRIVENI_DESK_ACCOUNTS=json.dumps({"water1":{"department":"TRV-water-urban","token":dept}}),
                 OPENAI_API_KEY="",TRIVENI_LLM_API_KEY="",ANTHROPIC_API_KEY=""))
        env.start()
        self.addCleanup(env.stop)
        self.c=TestClient(app,client=(self.id(),50000)).__enter__()
        self.addCleanup(self.c.__exit__,None,None,None)
        self.staff={"Authorization":"Bearer "+officer}
        self.admin={"Authorization":"Bearer "+reviewer}
        self.desk={"Authorization":"Bearer "+dept}

    def case(self,text,where="municipal_corporation-249234"):
        h={"X-Case-Token":secrets.token_urlsafe(32)}
        res=self.c.post("/api/cases",headers=h,json=dict(request_id=str(uuid4()),text=text,location_id=where))
        self.assertEqual(res.status_code,200,res.text)
        return res.json()["id"],h

    def get(self,path,h):
        r=self.c.get("/api"+path,headers=h)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def post(self,path,h,body):
        r=self.c.post("/api"+path,headers=h,json=body)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_coordinated_repair_and_individual_appeal(self):
        cid,owner=self.case("The water pipe is broken at the blue gate behind the post office.")
        other,person=self.case("Water leaks from the pipe behind the post office at the blue gate.")
        unrelated,_=self.case("The electricity transformer is broken.", "village-165655")
        self.assertEqual(self.c.get(f"/api/cases/{unrelated}/timeline",headers=self.desk).status_code,404)
        one=f"/cases/{cid}"
        two=f"/cases/{other}"
        action="/officer"+one+"/action"
        orig=self.get(one,owner)
        self.post("/officer"+two+"/decision",self.staff,dict(category="water",urgency="P2",department="TRV-water-urban",
             revision=self.get(two,person)["revision"],incident_id=orig["incident_id"],reason="Verified the same pipe asset and landmark."))
        self.assertEqual(len(self.get("/officer/incidents",self.desk)[0]["cases"]),2)
        img=io.BytesIO()
        Image.new("RGB",(12,12)).save(img,"PNG")
        ev=self.post(one+"/evidence",owner,dict(caption="Blue gate pipe identifier",image=base64.b64encode(img.getvalue()).decode()))["id"]
        self.assertEqual(self.c.get("/api"+two+"/evidence/"+ev,headers=person).status_code,404)
        self.assertEqual(self.c.get("/api"+one+"/evidence/"+ev,headers=owner).headers["content-type"],"image/jpeg")
        def act(which,**fields):
            r=self.get(one+"/timeline",owner)["work"]["revision"]
            return self.post(action,self.desk,dict(action=which,revision=r,note="Field crew checked the pipe.",**fields))
        act("accept",assignee="Water crew A")
        act("progress")
        act("clarify")
        self.post(one+"/message",owner,dict(note="नीले फाटक पर।"))
        proof=self.post(one+"/evidence",self.desk,dict(caption="Field inspection: repaired union held pressure."))["id"]
        act("resolve",evidence_id=proof)
        self.assertEqual(self.get(two+"/timeline",person)["evidence"][0]["id"],proof)
        self.post(one+"/feedback",owner,dict(cycle=1,outcome="confirmed",rating=5))
        self.assertEqual(self.post(two+"/feedback",person,dict(cycle=1,outcome="disputed",rating=2,note="Still leaking."))["status"],"reopened")
        act("progress")
        proof=self.post(one+"/evidence",self.desk,dict(caption="Follow-up repair and pressure test."))["id"]
        act("resolve",evidence_id=proof)
        for path,token in [(one,owner),(two,person)]:
            self.post(path+"/feedback",token,dict(cycle=2,outcome="confirmed",rating=5))
        self.post("/officer"+one+"/recognition",self.admin,dict(evidence_id=ev,reason="Evidence identified the repair site."))
        self.post(one+"/recognition-consent",owner,dict(public=True))
        stats=self.get("/state",self.admin)
        self.assertEqual((stats["complaints"],stats["incidents"],stats["verified"]),(3,2,1))
        self.assertEqual(len(self.get("/officer/audit?q=complaint_reopened",self.admin)),1)
        reopened=act("reopen")
        self.assertEqual(reopened["status"],"reopened")
        self.assertEqual(self.get(two+"/timeline",person)["work"]["status"],"reopened")
        per_case=self.get("/officer/audit?q=complaint_reopened",self.desk)
        self.assertTrue(any(e["actor"].startswith("desk/") and e["case_id"]==other for e in per_case))
        self.assertEqual(self.get("/officer/session",self.desk)["department"],"TRV-water-urban")
        self.assertEqual(self.c.get("/api/state",headers=self.desk).status_code,403)
        self.assertEqual(self.c.post("/api"+one+"/evidence",headers=owner,json={"caption":"Invalid file","image":"AAAA"}).status_code,422)

    def test_transfer_removes_access_and_emergency_messages_preserve_original(self):
        cid,owner=self.case("The water pipe is broken beside the school.")
        path="/cases/"+cid
        writes="/officer"+path
        intake=self.get(path,owner)
        # School can be a landmark. Central review handles an abstention before a scoped desk can see the case.
        if intake["current"]["suggested_department"] is None:
            self.assertEqual(self.c.get("/api"+path+"/timeline",headers=self.desk).status_code,404)
            self.post(writes+"/decision",self.staff,dict(revision=intake["revision"],category="water",urgency="P3",
                      department="TRV-water-urban",reason="Reviewed the water asset and verified the municipal area."))
        revision=self.get(path+"/timeline",self.desk)["work"]["revision"]
        self.post(writes+"/action",self.desk,dict(action="transfer",revision=revision,category="road",department="TRV-roads",
                  note="Field check identified a damaged road surface."))
        self.assertEqual(self.c.get("/api"+path+"/timeline",headers=self.desk).status_code,404)
        self.post(path+"/message",owner,{"note":"Now smoke and flames are visible."})
        data=self.get(path+"/timeline",owner)
        self.assertIn("active_fire",data["case"]["safety"])
        self.assertIn("TRV-fire",data["case"]["emergency_desks"])
        self.assertEqual(data["case"]["stage"],"urgent_review")
        msg=data["timeline"][-1]
        self.post(writes+"/interpret",self.staff,dict(source_event=msg["id"],translation="अब धुआँ और लपटें दिख रही हैं।",target_language="hi"))
        self.post(writes+"/action",self.staff,dict(action="approve_brief",revision=data["work"]["revision"],
                  note="Staff reviewed the updated risk indicators."))
        final=self.get(path+"/timeline",owner)
        self.assertEqual(final["timeline"][-2]["note"],msg["note"])
        self.assertEqual(final["timeline"][-2]["translation_language"],"hi")
        self.assertEqual(final["timeline"][-1]["kind"],"officer_approved_action")
        self.assertEqual(self.get("/state",self.admin)["priority"],{"P1":1})

    def test_reviewed_route_and_emergency_floor(self):
        phrase="The streetlight lamp outside the clinic is broken and our lane is dark."
        cid,owner=self.case(phrase)
        original=self.get("/cases/"+cid,owner)
        self.assertEqual(original["current"]["category"],"streetlight")
        path="/officer/cases/"+cid
        self.post(path+"/decision",self.staff,dict(category="power",department="TRV-power",urgency="P2",
                  revision=original["revision"],reason="Maintenance verified that the lamp supply belongs to the power desk."))
        seq=next(e["seq"] for e in self.get(path+"/audit",self.staff) if e["action"]=="officer_decision")
        self.post(path+"/approve-example/"+str(seq),self.admin,{})
        for action in ["propose","activate"]:
            self.post("/officer/routing-changes/"+str(seq),self.admin,{"action":action})
        next_id,_=self.case(phrase+" Please inspect it today.")
        decision=next(r for r in self.get("/officer/cases",self.staff) if r["id"]==next_id)
        self.assertEqual((decision["original"]["category"],decision["current"]["category"]),("streetlight","power"))
        self.assertTrue(any(e["action"]=="routing_rule_applied" for e in self.get("/officer/cases/"+next_id+"/audit",self.staff)))
        emergency,person=self.case("Lamp is on fire and there is smoke.")
        self.assertEqual(self.get("/cases/"+emergency,person)["current"]["urgency"],"P1")
        self.assertFalse(any(e["action"]=="routing_rule_applied" for e in self.get("/officer/cases/"+emergency+"/audit",self.staff)))

    def test_seeded_acceptance_and_repeat_award(self):
        with patch.dict(os.environ,{"TRIVENI_DEMO_MODE":"1","TRIVENI_DEMO_SECRET":secrets.token_urlsafe(32)}):
            asyncio.run(demo.seed())
            asyncio.run(demo.seed())
            tickets=[demo.receipt_for(f"D-{i:03}") for i in range(1,14)]
        paths=["/cases/TC-"+t["request_id"].replace("-","") for t in tickets]
        owners=[{"X-Case-Token":t["token"]} for t in tickets]
        groups=self.get("/officer/incidents",self.desk)
        self.assertEqual(sorted(len(g["cases"]) for g in groups),[1,12])
        self.assertEqual(len(set(paths)),13)
        home=self.get(paths[0],owners[0])["incident_id"]
        self.assertNotEqual(self.get(paths[-1],owners[-1])["incident_id"],home)
        for path,owner in zip(paths[:12],owners):
            self.assertEqual(self.get(path,owner)["incident_id"],home)
        for path in paths[1:12]:
            log=self.get("/officer"+path+"/audit",self.admin)
            linked=next(e for e in log if e["action"]=="incident_linked")
            self.assertGreaterEqual(len(linked["evidence_refs"]),2)
            self.assertEqual(linked["source"],"officer-verified")
        path=paths[0]
        ev=self.post(path+"/evidence",owners[0],{"caption":"Blue gate pipe marker for the water crew."})["id"]
        def act(action,**fields):
            rev=self.get(path+"/timeline",self.desk)["work"]["revision"]
            return self.post("/officer"+path+"/action",self.desk,dict(action=action,revision=rev,note="Field crew verified this repair.",**fields))
        act("accept",assignee="Municipal repair crew")
        act("progress")
        proof=self.post(path+"/evidence",self.desk,{"caption":"New joint held pressure at the blue gate."})["id"]
        act("resolve",evidence_id=proof)
        for item,owner in zip(paths[:12],owners):
            self.assertEqual(self.get(item+"/timeline",owner)["work"]["assignee"],"Municipal repair crew")
            self.post(item+"/feedback",owner,{"cycle":1,"outcome":"confirmed","rating":5})
        award={"evidence_id":ev,"reason":"Verified the landmark and contributing evidence."}
        self.assertEqual(self.c.post("/api/officer"+path+"/recognition",headers=self.desk,json=award).status_code,403)
        self.post("/officer"+path+"/recognition",self.admin,award)
        self.assertEqual(self.c.post("/api/officer"+path+"/recognition",headers=self.admin,json=award).status_code,409)
        self.assertEqual(self.get(path+"/timeline",owners[0])["recognition"]["points"],5)
        state=self.get("/state",self.admin)
        self.assertEqual((state["verified"],state["complaints"],state["incidents"]),(1,13,2))
        score=state["performance"]["TRV-water-urban"]["demo_quality_score"]
        self.assertEqual(state["performance"]["TRV-water-urban"]["demo_rank"],1)
        self.post(path+"/feedback",owners[0],{"cycle":1,"outcome":"disputed","rating":1,"note":"Joint leaking again."})
        self.assertLess(self.get("/state",self.admin)["performance"]["TRV-water-urban"]["demo_quality_score"],score)
        split_path=paths[1]
        split_case=self.get(split_path,owners[1])
        self.post("/officer"+split_path+"/decision",self.staff,dict(category="water",urgency="P2",department="TRV-water-urban",
                  revision=split_case["revision"],link_action="separate",reason="Follow-up inspection identified another pipe."))
        archived=self.get(split_path+"/timeline",owners[1])
        self.assertNotEqual(archived["work"]["incident_id"],home)
        self.assertEqual(archived["feedback"][0]["incident_id"],home)
        self.assertEqual(archived["case_status"],"new")
        self.assertIn(proof,[v["id"] for v in archived["evidence"]])
        emergency,owner=self.case("बाज़ार में आग लगी है और धुआँ उठ रहा है।")
        path="/cases/"+emergency
        detail=self.get(path+"/timeline",owner)
        self.assertEqual((detail["case"]["current"]["urgency"],detail["case"]["run_info"]["fallback"]),("P1","missing_credentials"))
        self.post(path+"/message",owner,{"note":"Smoke is now visible at the exit."})
        source=self.get(path+"/timeline",owner)["timeline"][-1]
        self.post("/officer"+path+"/interpret",self.staff,{"source_event":source["id"],"target_language":"hi","translation":"निकास पर धुआँ है।"})
        self.post("/officer"+path+"/action",self.staff,{"action":"approve_brief","revision":detail["work"]["revision"],"note":"Reviewed observations and location."})
        self.assertEqual(self.get(path+"/timeline",owner)["timeline"][-1]["kind"],"officer_approved_action")

    def test_concurrent_receipt_and_late_link_evidence(self):
        owner={"X-Case-Token":secrets.token_urlsafe(32)}
        body={"request_id":str(uuid4()),"text":"The water pipe behind the post office leaks.","location_id":"municipal_corporation-249234"}
        with ThreadPoolExecutor(max_workers=8) as pool:
            replies=list(pool.map(lambda _:self.c.post("/api/cases",json=body,headers=owner),range(8)))
        self.assertEqual({r.status_code for r in replies},{200})
        self.assertEqual(len({r.json()["id"] for r in replies}),1)
        with cases.connection() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM triage_cases").fetchone()[0],1)
        cid=replies[0].json()["id"]
        peer,_=self.case("The water pipe leaks at the post office blue gate.")
        elsewhere,_=self.case("The water pipe leaks at the post office blue gate.","village-165655")
        eid=self.post("/cases/"+cid+"/evidence",owner,{"caption":"The pipe is at the blue gate of the post office."})["id"]
        row=next(r for r in self.get("/officer/cases",self.staff) if r["id"]==cid)
        candidate,=row["candidates"]
        self.assertIn(eid,candidate["evidence_refs"])
        self.assertEqual(candidate["evidence_ref"],"report:"+peer)
        self.assertNotIn(elsewhere,str(candidate))
        change=dict(revision=row["revision"],category="water",urgency="P3",department="TRV-water-urban",reason="Crew verified the pipe.")
        path="/officer/cases/"+cid+"/decision"
        rejected=self.post(path,self.staff,{**change,"link_action":"reject"})
        self.assertEqual(rejected["candidates"],[])
        self.assertEqual(rejected["incident_id"],row["incident_id"])
        linked=self.post(path,self.staff,{**change,"revision":rejected["revision"],"incident_id":candidate["incident_id"]})
        kept=self.post(path,self.staff,{**change,"revision":linked["revision"],"urgency":"P2"})
        self.assertEqual(kept["incident_id"],linked["incident_id"])
        sep=self.post(path,self.staff,{**change,"revision":kept["revision"],"link_action":"separate"})
        self.assertNotEqual(sep["incident_id"],kept["incident_id"])

    def test_storage_validation_access_and_readiness(self):
        body={"request_id":str(uuid4()),"text":"   "}
        owner={"X-Case-Token":secrets.token_urlsafe(32)}
        self.assertEqual(self.c.post("/api/cases",json=body,headers=owner).status_code,422)
        self.assertEqual(self.c.post("/api/cases",json={**body,"unknown":"private-marker"},headers=owner).json(),
                         {"detail":"Invalid request. Check the required fields and their lengths."})
        with patch.dict(os.environ,{"TRIVENI_DATA_DB":str(Path(os.environ["TRIVENI_DATA_DB"]).parent)}):
            self.assertEqual(self.c.get("/api/health").status_code,503)
            failed=self.c.post("/api/cases",json={**body,"text":"Water supply is interrupted."},headers=owner)
            self.assertEqual(failed.status_code,503)
            self.assertNotIn("id",failed.json())
        self.assertTrue(self.get("/health",{})["ok"])
        legacy=self.post("/analyze",{},{"text":"The municipal water supply is interrupted."})
        token=legacy["receipt"]["token"]
        self.assertEqual(self.get("/cases/"+legacy["case_id"],{"X-Case-Token":token})["id"],legacy["case_id"])
        cid,owner=self.case("The power transformer failed.","village-165655")
        other,_=self.case("The power transformer failed.","village-165576")
        key=secrets.token_urlsafe(32)
        with patch.dict(os.environ,{"TRIVENI_DESK_ACCOUNTS":json.dumps({"local":{"department":"TRV-power","token":key,"location_ids":["village-165655"]}})}):
            local={"Authorization":"Bearer "+key}
            self.assertEqual(self.get("/officer/incidents",local)[0]["cases"],[cid])
            self.assertNotIn(other,str(self.get("/officer/audit",local)))
            self.assertEqual(self.c.get("/api/cases/"+other+"/timeline",headers=local).status_code,404)
            self.assertEqual(self.c.get("/api/state",headers=local).status_code,403)
        self.assertEqual(self.c.get("/api/cases/"+cid,headers={"X-Case-Token":"invalid"}).status_code,404)
        self.assertEqual(self.c.get("/api/officer/session",headers={"Authorization":"Bearer invalid"}).status_code,403)
        self.assertEqual(self.c.get("/api/cases/"+cid,headers=owner).headers["cache-control"],"no-store")

    def test_repeated_danger_after_closure_escalates(self):
        cid,owner=self.case("Smoke and flames inside the workshop.")
        path="/cases/"+cid
        def act(action,**fields):
            rev=self.get(path+"/timeline",owner)["work"]["revision"]
            return self.post("/officer"+path+"/action",self.staff,dict(action=action,revision=rev,note="Officer reviewed the incident.",**fields))
        act("assign",assignee="Case officer")
        proof=self.post(path+"/evidence",self.staff,{"caption":"Field team reported the incident resolved."})["id"]
        act("resolve",evidence_id=proof)
        self.post(path+"/feedback",owner,{"cycle":1,"outcome":"confirmed","rating":5})
        self.post(path+"/message",owner,{"note":"There are flames again."})
        data=self.get(path+"/timeline",owner)
        self.assertEqual((data["case_status"],data["case"]["stage"]),("escalated","urgent_review"))
        self.assertEqual(self.get("/state",self.admin)["verified"],0)

    def test_sla_search_private_text_and_ineligible_award(self):
        from server.operations import DESKS
        cid,owner=self.case("The water pipe at O'Brien's <west gate> leaks.")
        path="/cases/"+cid
        with cases.connection(True) as db:
            db.execute("UPDATE triage_cases SET received=received-? WHERE id=?",
                       ((DESKS["TRV-water-urban"]["demo_first_review_hours"]+1)*3600,cid))
        row=self.get("/officer/incidents",self.desk)[0]
        self.assertTrue(row["overdue"])
        from server.notifications import reminders
        for _ in range(2):reminders()
        notifications=self.get("/officer/notifications",self.desk)
        self.assertEqual(len([n for n in notifications if n["case_id"]==cid and n["event"]=="overdue_review"]),1)
        self.assertIn("overdue_review",[n["event"] for n in self.get(path+"/notices",owner)["items"]])
        self.assertEqual(self.get("/state",self.admin)["overdue"],1)
        self.assertEqual(self.get("/officer/audit?q=O%27Brien",self.admin),[])
        self.assertIn("<west gate>",self.get(path+"/timeline",owner)["original_text"])
        eid=self.post(path+"/evidence",owner,{"caption":"Location of the damaged joint."})["id"]
        res=self.c.post("/api/officer"+path+"/recognition",headers=self.admin,json={"evidence_id":eid,"reason":"Unverified repair."})
        self.assertEqual(res.status_code,422)
        self.assertIsNone(self.get(path+"/timeline",owner)["recognition"])
        self.post("/officer"+path+"/action",self.desk,{"action":"accept","revision":0,"note":"Accepted pipe repair."})
        self.assertEqual(self.get("/state",self.admin)["overdue"],0)
        self.assertEqual(self.get("/state",self.admin)["performance"]["TRV-water-urban"]["on_time_reviews"],0)

    def test_append_only_log_and_bounded_intake(self):
        cid,owner=self.case("The municipal street lamp has failed.")
        with cases.connection(True) as db,self.assertRaises(sqlite3.IntegrityError):
            db.execute("DELETE FROM triage_log WHERE case_id=?",(cid,))
        self.assertEqual(self.c.delete("/api/officer/cases/"+cid+"/audit",headers=owner).status_code,405)
        self.assertEqual(self.c.post("/api/cases",headers=owner,json={"text":"x"*33000}).status_code,413)
        # Cheap validation-only requests exercise the configured per-minute admission policy.
        statuses=[self.c.post("/api/cases",headers=owner,json={}).status_code for _ in range(90)]
        self.assertIn(422,statuses)
        self.assertEqual(statuses[-1],429)
        self.assertEqual(self.get("/cases/"+cid,owner)["id"],cid)
