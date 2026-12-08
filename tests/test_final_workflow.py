"""Fictional accident from a citizen receipt through the scoped desks, closure, appeal and reviewed feedback."""
import base64
import io
import json
import wave
from PIL import Image
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import tempfile
import time
import unittest
from unittest.mock import AsyncMock,patch
import httpx
from uuid import uuid4
from fastapi.testclient import TestClient
from server.main import app
from server.notifications import deliver

class FinalWorkflow(unittest.TestCase):
    def setUp(self):
        tmp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        place="municipal_corporation-249234"
        resource=tmp/"exercise-resources.json"
        resource.write_text(json.dumps([dict(name="Fictional hospital for acceptance testing",kind="hospital",lat=26.851,lon=80.949,accuracy_m=10,verified_until=int(time.time())+600,source="https://facility.example/exercise",location_id=place)]))
        self.auth={}
        desks={}
        for name,desk in {"police":"TRV-police","medical":"TRV-health","water":"TRV-water-urban"}.items():
            secret=secrets.token_hex(24);self.auth[name]={"Authorization":"Bearer "+secret}
            desks[name]=dict(token=secret,department=desk,location_ids=[place])
        admin=secrets.token_hex(24);self.admin={"Authorization":"Bearer "+admin}
        self.enterContext(patch.dict(os.environ,TRIVENI_DATA_DB=str(tmp/"cases.sqlite3"),TRIVENI_RESOURCE_DIRECTORY=str(resource),TRIVENI_SMTP_HOST="",
            TRIVENI_REVIEWER_TOKEN=admin,TRIVENI_DESK_ACCOUNTS=json.dumps(desks),TRIVENI_LLM_API_KEY="",OPENAI_API_KEY="",ANTHROPIC_API_KEY="",TRIVENI_EMBEDDING_MODEL=""))
        self.client=self.enterContext(TestClient(app,client=(self._testMethodName,40045)))
        self.owner={"X-Case-Token":secrets.token_hex(24)}
        self.place=place

    def call(self,method,path,auth,body=None,status=200):
        res=self.client.request(method,"/api"+path,headers=auth,json=body)
        self.assertEqual(res.status_code,status,(path,res.text))
        return res.json()

    def test_private_attachments_retries_and_technical_support(self):
        create=lambda: self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="The water pipe leaks outside the exercise gate.",location_id=self.place))["id"]
        cid=create();other=create();path="/cases/"+cid+"/communications"
        clip=io.BytesIO()
        with wave.open(clip,"wb") as wav:
            wav.setparams((1,2,8000,80,"NONE","NONE"));wav.writeframes(bytes(160))
        photo=io.BytesIO();Image.new("RGB",(12,12),"blue").save(photo,"PNG")
        for mime,data in [("audio/wav",clip.getvalue()),("image/png",photo.getvalue())]:
            body=dict(request_id=str(uuid4()),channel="private",note="Private test attachment",
                      attachment=dict(mime=mime,content=base64.b64encode(data).decode()))
            saved=self.call("POST",path,self.owner,body)
            self.assertEqual(self.call("POST",path,self.owner,body),saved)
            self.call("POST",path,self.owner,dict(body,note="Different text"),409)
            self.call("POST",path,self.owner,dict(body,channel="community",request_id=str(uuid4())),422)
            end=f"/{saved['id']}/media"
            res=self.client.get("/api"+path+end,headers=self.owner)
            self.assertEqual(res.status_code,200);self.assertIn("no-store",res.headers["cache-control"])
            if mime.startswith("audio"):self.assertEqual(res.content,data)
            else:self.assertEqual(Image.open(io.BytesIO(res.content)).format,"JPEG")
            self.call("GET","/cases/"+other+"/communications"+end,self.owner,status=404)
            self.call("GET",path+end,self.auth["police"],status=404)
            self.assertEqual(self.client.get("/api"+path+end,headers=self.auth["water"]).status_code,200)
        self.assertEqual(len(self.call("GET",path,self.owner)["channels"]["private"]),2)
        problem=self.call("POST","/support/technical",{},dict(component="Map",description="Exercise map tiles failed to load."))["id"]
        self.assertEqual(self.call("GET","/officer/technical-reports",self.admin)[0]["id"],problem)
        self.call("GET","/officer/technical-reports",{},status=403)

    def test_department_score_after_verified_repairs_and_recurrence(self):
        desk=self.admin
        for i,site in enumerate([self.place]*5+["village-165576"]*6+["village-165655"]*6):
            if i==5:
                # Separate field team client for the rural repairs.
                self.client=self.enterContext(TestClient(app,client=("rural-team",40045)))
            cid=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text=f"The water pipe leaks at exercise site {i}.",location_id=site))["id"]
            path="/cases/"+cid
            def action(kind,**kw):
                revision=self.call("GET",path+"/timeline",self.owner)["work"]["revision"]
                self.call("POST","/officer"+path+"/action",desk,dict(action=kind,revision=revision,note="Exercise crew recorded the inspection.",**kw))
            action("accept");action("progress")
            proof=self.call("POST",path+"/evidence",desk,dict(caption="Completed water pipe repair and site inspection."))["id"]
            action("resolve",evidence_id=proof)
            self.call("POST",path+"/feedback",self.owner,dict(cycle=1,outcome="confirmed",rating=5,note="Confirmed water supply is restored."))
        group=self.call("GET","/performance?category=water&area="+site,{})["groups"][0]
        self.assertEqual(group["volume"],6);self.assertEqual(group["workload_band"],"5–9")
        self.assertEqual(group["score"],100);self.assertEqual(group["rank"],1)
        overall=self.call("GET","/performance?category=water",{})["groups"]
        self.assertEqual([r["rank"] for r in overall if r["area_kind"]=="village"],[1,1])
        self.assertIsNone(next(r["rank"] for r in overall if r["location_id"]==self.place))
        self.call("POST",path+"/feedback",self.owner,dict(cycle=1,outcome="disputed",rating=2,note="The same reported joint leaks again."))
        after=self.call("GET","/performance?category=water&area="+site,{})["groups"][0]
        self.assertEqual(after["reopened"],1);self.assertLess(after["score"],group["score"])
        ranks={r["location_id"]:r["rank"] for r in self.call("GET","/performance?category=water",{})["groups"]}
        self.assertEqual(ranks,{"village-165576":1,site:2,self.place:None})

    def test_multilingual_preview_is_private_idempotent_and_reused(self):
        from server.cases import assess
        texts=["हमारे मोहल्ले में तीन दिन से पानी नहीं आ रहा है।","हमरे गाँव मा तीन दिन से पानी नाहीं आवत है।",
               "हमनी के गाँव में तीन दिन से पानी नइखे आवत।","Hamare area mein 3 din se water supply nahi aa rahi hai.",
               "Our village has had no water supply for three days."]
        for language,text in zip(("hi","awa","bho","hinglish","en"),texts):
            body=dict(request_id=str(uuid4()),text=text,location_id="village-165576")
            with patch("server.cases.assess",wraps=assess) as observed:
                draft=self.call("POST","/intake-preview",self.owner,body)
                self.assertEqual(draft,self.call("POST","/intake-preview",self.owner,body))
                self.assertEqual((draft["decision"]["category"],draft["decision"]["suggested_department"]),("water","TRV-water-rural"))
                self.assertTrue(draft["fallback"]);self.assertTrue(draft["normalized"])
                self.assertEqual(draft["decision"]["language"],language)
                cid="TC-"+body["request_id"].replace("-","")
                self.call("GET","/cases/"+cid,self.owner,status=404)
                self.call("POST","/intake-preview",{"X-Case-Token":"a"*48},body,409)
                self.call("POST","/intake-preview",self.owner,dict(body,text="Edited report"),409)
                receipt=self.call("POST","/cases",self.owner,body)
                self.assertEqual(receipt["id"],cid)
                saved=self.call("GET","/cases/"+cid,self.owner)
                self.assertEqual(saved["current"]["category"],draft["decision"]["category"])
                self.assertEqual(receipt["id"],self.call("POST","/cases",self.owner,body)["id"])
                self.assertEqual(observed.await_count,1)
        danger=self.call("POST","/intake-preview",self.owner,dict(request_id=str(uuid4()),text="Two passengers are injured and one is unconscious."))
        self.assertEqual((danger["reported_people"],danger["decision"]["urgency"]),(2,"P1"))
        self.assertTrue(danger["decision"]["emergency_indicators"])

    def test_reviewed_quality_consent_volume_and_reopened_repair(self):
        from datetime import datetime,timezone
        def account(alias):
            body=dict(alias=alias,password=secrets.token_hex(20))
            self.call("POST","/citizen/register",{},body)
            return {"Authorization":"Bearer "+self.call("POST","/citizen/login",{},body)["token"]}
        high=account("few_useful");many=account("many_average")
        board="/citizen/rankings?basis=quality"
        def review(i,account,score):
            receipt=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text=f"The water pipe leaks at exercise stand {i}.",location_id="village-165576"))
            cid=receipt["id"];path="/cases/"+cid;rubric="/officer"+path+"/contribution-review"
            self.call("POST","/citizen/wallet/"+cid,{**account,**self.owner},{})
            body=dict(cycle=1,revision=0,usefulness=score,accuracy=score,assistance=score,participation=score,reason="A reviewer confirmed the asset, repair and reported observations.")
            self.call("POST",rubric,self.admin,body,422)
            def action(kind,**kw):
                w=self.call("GET",path+"/timeline",self.owner)["work"]
                self.call("POST","/officer"+path+"/action",self.admin,dict(action=kind,revision=w["revision"],note="Exercise crew reviewed the site.",**kw))
            action("accept");action("progress")
            eid=self.call("POST",path+"/evidence",self.admin,dict(caption="Field proof of the repair at the reported stand."))["id"]
            action("resolve",evidence_id=eid)
            self.call("POST",path+"/feedback",self.owner,dict(cycle=1,outcome="confirmed",rating=4,note="I confirm the repair."))
            self.call("POST",rubric,self.owner,body,403)
            self.call("POST",rubric,self.admin,body)
            self.call("POST",rubric,self.admin,body,409)
            return path
        first=review(1,high,4)
        self.assertIsNone(self.call("GET",board,high)["mine"]["rank"])
        second=review(2,high,4)
        for i in range(3,6):review(i,many,2)
        current=self.call("GET",board,high)
        self.assertEqual(current["rows"],[])
        self.assertEqual((current["eligible"],current["mine"]["score"],current["mine"]["rank"]),(2,100,1))
        self.assertEqual(self.call("GET",board,many)["mine"]["rank"],2)
        prefs=self.call("GET","/citizen/profile",high);prefs.pop("has_photo")
        self.call("POST","/citizen/profile",high,dict(prefs,display_name="Test contributor",public_ranking=True))
        month=datetime.now(timezone.utc).strftime("%Y-%m")
        public=self.call("GET",board+"&month="+month,{})["rows"]
        self.assertEqual([(v["name"],v["count"]) for v in public],[("Test contributor",2)])
        self.assertNotIn(first,json.dumps(public))
        self.assertEqual(self.call("GET",board+"&quarter=2020-Q1",{})["eligible"],0)
        profile=self.call("GET","/citizen/contributions",high)["quality"]
        self.assertTrue(profile["districts"]);self.assertEqual(len(profile["reviews"]),2)
        self.call("POST","/citizen/profile",high,dict(prefs,public_ranking=False))
        self.assertEqual(self.call("GET",board,{})["rows"],[])
        flag_path=first+"/verification"
        def integrity(previous,state,actor):
            return self.call("POST",flag_path,actor,dict(previous=previous,state=state,reason="Authorized exercise review of available evidence."))["reviews"][-1]["id"]
        flag=integrity(0,"needs_verification",self.admin)
        self.assertEqual(self.call("GET",board,high)["mine"]["rank"],1)
        finding=integrity(flag,"confirmed_bogus",self.admin)
        self.assertIsNone(self.call("GET",board,high)["mine"]["rank"])
        appeal=integrity(finding,"appealed",self.owner)
        integrity(appeal,"genuine",self.admin)
        self.assertEqual(self.call("GET",board,high)["mine"]["rank"],1)
        self.call("POST",second+"/feedback",self.owner,dict(cycle=1,outcome="disputed",rating=2,note="The reported fault has returned."))
        self.assertIsNone(self.call("GET",board,high)["mine"]["rank"])

    def test_confirmed_delivery_requires_provider_evidence(self):
        secret=secrets.token_hex(32)
        with patch.dict(os.environ,TRIVENI_SMTP_HOST="smtp.example",TRIVENI_SMTP_FROM="test@sender.example",
                        TRIVENI_SMTP_SANDBOX_TO="desk@test.example",TRIVENI_GOV_EMAIL_AUTHORIZED="0",
                        TRIVENI_PUBLIC_ORIGIN="https://portal.example",TRIVENI_DELIVERY_WEBHOOK_SECRET=secret),patch("server.notifications.smtplib.SMTP") as smtp:
            case=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="Water leaking at the library gate.",location_id=self.place))
            while deliver():pass
            item=next(n for n in self.call("GET","/officer/notifications",self.admin) if n["case_id"]==case["id"])
            self.assertEqual(item["state"],"smtp_accepted")
            msg=smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertEqual(msg["To"],"desk@test.example")
            raw=json.dumps(dict(notification_id=item["id"],case_id=case["id"],outcome="delivered")).encode()
            stamp=str(int(time.time()))
            path="/api/officer/notifications/delivery-confirmation"
            headers={"Content-Type":"application/json","X-Delivery-Time":stamp}
            self.assertEqual(self.client.post(path,headers=headers,content=raw).status_code,403)
            headers["X-Delivery-Signature"]=hmac.new(secret.encode(),stamp.encode()+b"."+raw,hashlib.sha256).hexdigest()
            for _ in range(2):
                res=self.client.post(path,headers=headers,content=raw)
                self.assertEqual(res.json(),{"state":"provider_delivered"})

    def test_manual_split_preserves_original_and_rejects_duplicate(self):
        text="The pole lamp flickers nearby. The tap yields brown water."
        case=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text=text,location_id=self.place))
        path="/officer/cases/"+case["id"]+"/reviewed-split"
        body={"reason":"Reviewed two independent assets in the citizen report.","faults":[
            {"quote":"pole lamp flickers","category":"streetlight","department":"TRV-lighting"},
            {"quote":"tap yields brown water","category":"water","department":"TRV-water-urban"}]}
        self.call("POST",path,self.auth["water"],body,403)
        result=self.call("POST",path,self.admin,body)
        self.assertEqual(len(result["children"]),2)
        self.call("POST",path,self.admin,body,409)
        parent=self.call("GET","/cases/"+case["id"]+"/timeline",self.owner)
        self.assertEqual(parent["original_text"],text)
        self.assertEqual(len(parent["children"]),2)

    def test_linked_receipt_privacy_and_public_minimum(self):
        def new(text,headers):
            body=dict(request_id=str(uuid4()),text=text,location_id=self.place)
            return self.call("POST","/cases",headers,body)["id"]
        other={"X-Case-Token":secrets.token_hex(24)}
        one=new("The water pipe leaks at the blue gate behind the post office.",self.owner)
        two=new("Water leaks from the pipe behind the post office at the blue gate.",other)
        initial=self.call("GET","/cases/"+one,self.owner);second=self.call("GET","/cases/"+two,other)
        self.call("POST","/officer/cases/"+two+"/decision",self.admin,dict(category="water",urgency=initial["current"]["urgency"],department="TRV-water-urban",revision=second["revision"],incident_id=initial["incident_id"],reason="A field review confirmed the reported pipe and landmark."))
        path="/cases/"+one+"/communications"
        self.call("POST",path,self.owner,dict(channel="private",note="Owner-only details at a private address."))
        pending=self.call("POST",path,self.owner,dict(channel="community",note="Unreviewed observation with private address."))
        def peer():return self.call("GET","/cases/"+two+"/communications",other)["channels"]
        self.assertEqual(peer()["community"],[]);self.assertEqual(peer()["private"],[])
        self.call("POST","/officer/cases/"+one+"/community/"+str(pending["id"]),self.admin,dict(decision="published",public_text="A pipe leak was reported at the gate."))
        self.assertEqual([r["note"] for r in peer()["community"]],["A pipe leak was reported at the gate."])
        self.assertEqual(peer()["private"],[])
        for i in range(5):
            new(f"The water pipe leaks at separate site number {i}.",self.owner)
        result=self.call("GET","/performance?category=water&area="+self.place,{})
        self.assertEqual(len(result["groups"]),1,result)
        self.assertEqual(result["groups"][0]["volume"],5)
        self.assertIsNone(result["groups"][0]["score"])
        self.assertEqual(self.call("GET","/performance?category=power",{})["groups"],[])
        self.assertNotIn(one,json.dumps(result))

    def test_accident_to_closure_and_reopening(self):
        get=lambda p,h:self.call("GET",p,h)
        post=lambda p,h,b:self.call("POST",p,h,b)
        cid=post("/cases",self.owner,dict(request_id=str(uuid4()),text="Road accident. Two passengers are injured. A passenger is unconscious.",location_id=self.place,location="Market exercise GPS 26.850, 80.950 (reported accuracy ±8 m)"))["id"]
        case="/cases/"+cid;staff="/officer"+case; police=self.auth["police"];medical=self.auth["medical"];water=self.auth["water"]
        def ticket():return get(case+"/timeline",self.owner)
        def act(action,note,**kw):return post(staff+"/action",police,dict(action=action,note=note,revision=ticket()["work"]["revision"],**kw))
        details=ticket()
        self.assertEqual(details["case"]["current"]["urgency"],"P1")
        self.assertEqual(details["credibility"]["reported_people"],2)
        self.assertIsNone(details["credibility"]["classification_confidence"])
        self.assertTrue(details["case"]["run_info"]["fallback"])
        self.assertEqual(get("/officer/command-center",police)["incidents"][0]["map_category"],"accident")
        invite=get("/officer/assistance",medical)[0]
        self.assertTrue(invite["can_respond"])
        self.assertEqual(get("/officer/command-center",water)["incidents"],[])
        self.call("GET",case+"/communications",water,status=404)
        while deliver():pass
        notices=get("/officer/notifications",police)
        self.assertIn("sandbox_delivered",[v["state"] for v in notices])
        self.assertEqual(get("/officer/tactical",police)["points"][0]["accuracy_m"],8)
        resource=get(staff+"/response",police)["resources"][0]
        self.assertGreater(resource["straight_line_m"],0)
        route_body={k:resource[k] for k in ("name","source")}
        self.call("POST",staff+"/assistance/road-route",police,route_body,503)
        transport=AsyncMock(return_value=httpx.Response(200,request=httpx.Request("GET","https://router.example"),json={"code":"Ok","routes":[{"distance":800,"duration":70,"geometry":{"coordinates":[[80.949,26.851],[80.95,26.85]]}}]}))
        with patch.dict(os.environ,TRIVENI_ROAD_ROUTER_URL="https://router.example"),patch("server.tactical.httpx.AsyncClient.get",transport):
            route=post(staff+"/assistance/road-route",police,route_body)
            self.assertEqual((route["road_m"],route["travel_seconds"]),(800,70))
            self.assertEqual(route["line"][0],[26.851,80.949])
            self.call("POST",staff+"/assistance/road-route",water,route_body,404)
            self.assertEqual(transport.await_count,1)
        post("/officer/assistance/"+invite["id"],medical,dict(state="acknowledged",reason="Fictional medical desk accepts consultation."))
        post(staff+"/assistance/response",medical,dict(state="awaiting_approval",note="Exercise support awaits approval."))
        self.call("POST",staff+"/assistance/response",medical,dict(state="arrived",note="Invalid skipped stage."),409)
        act("accept","Police desk acknowledges the exercise receipt.")
        act("progress","Authorized personnel completed a site inspection.")
        post(case+"/communications",police,dict(channel="official",note="Inspection entered in the exercise record."))
        post(case+"/communications",self.owner,dict(channel="private",note="Additional details for the case officer."))
        self.assertEqual(get(case+"/communications",medical)["channels"]["private"],[])
        post(case+"/communications",medical,dict(channel="official",note="Medical desk has reviewed the shared exercise."))
        eid=post(case+"/communications",self.owner,dict(channel="community",note="The approach is clear at this site."))["id"]
        post(staff+"/community/"+str(eid),self.admin,dict(decision="published",public_text="The approach was reported clear."))
        ch=get(case+"/communications",self.owner)
        self.assertEqual(ch["channels"]["community"][0]["note"],"The approach was reported clear.")
        self.assertGreater(ch["unread"]["official"],0)
        post(case+"/communications/read",self.owner,dict(channel="official",through=ch["channels"]["official"][-1]["id"]))
        self.assertEqual(get(case+"/communications",self.owner)["unread"]["official"],0)
        self.call("POST",case+"/communications",self.owner,dict(channel="official",note="Unauthorized official update"),403)
        self.call("GET",case+"/communications",{"X-Case-Token":secrets.token_hex(24)},status=404)
        account=dict(alias="exercise_reporter",password=secrets.token_hex(20))
        post("/citizen/register",{},account);wallet={"Authorization":"Bearer "+post("/citizen/login",{},account)["token"]}
        post("/citizen/wallet/"+cid,{**wallet,**self.owner},{})
        thin=post(case+"/evidence",police,dict(caption="Done"))["id"]
        self.call("POST",staff+"/action",police,dict(revision=ticket()["work"]["revision"],action="resolve",note="Exercise completion.",evidence_id=thin),422)
        eid=post(case+"/evidence",police,dict(caption="Exercise completion evidence. The reported obstruction was cleared and inspected."))["id"]
        act("resolve","Inspection and clearance evidence submitted.",evidence_id=eid)
        self.assertEqual(post(case+"/feedback",self.owner,dict(cycle=1,outcome="confirmed",rating=5,note="I confirm the outcome remotely."))["status"],"verified")
        self.assertEqual(get("/officer/tactical",police)["points"],[])
        history=get("/officer/command-center",police)["incidents"][0]
        self.assertEqual(history["status"],"verified");self.assertIsNotNone(history["acknowledged_at"])
        self.assertEqual(get("/officer/insights",police)["resolved"],1)
        rank=get("/citizen/contributions",wallet);self.assertEqual(rank["state"],{"rank":1,"eligible":1})
        self.assertEqual(rank["resolved_incidents"],1);self.assertGreater(rank["points"],0)
        public="/citizen/rankings"
        self.assertEqual(get(public,{})["rows"],[])
        self.assertEqual(get(public,{})["eligible"],1)
        prefs=get("/citizen/profile",wallet);self.assertFalse(prefs.pop("has_photo"))
        post("/citizen/profile",wallet,dict(prefs,display_name="Exercise Contributor",public_ranking=True))
        self.assertEqual(get(public,{})["rows"],[{"rank":1,"name":"Exercise Contributor","points":rank["points"]}])
        area=next(iter(rank["districts"]))
        self.assertEqual(get(public+"?district_filter="+area,{})["eligible"],1)
        self.assertNotIn(cid,json.dumps(get(public,{})));self.assertNotIn(account["alias"],json.dumps(get(public,{})))
        post("/citizen/profile",wallet,dict(prefs,public_ranking=False))
        self.assertEqual(get(public,{})["rows"],[])
        item=get("/officer/feedback-reviews",self.admin)[0]
        self.assertEqual(item["state"],"pending")
        result=post("/officer/feedback-reviews/"+cid+"/"+history["incident_id"]+"/1",self.admin,{"decision":"approved"})
        self.assertNotIn("case_id",result["example"])
        audit={e["action"] for e in get("/officer/command-center/"+cid,police)["audit"]}
        self.assertTrue({"received","analysis_failed","assistance_requested","notification_delivery","assignment_accepted","resolution_submitted","citizen_feedback_received","feedback_example_reviewed"}<=audit)
        post(case+"/feedback",self.owner,dict(cycle=1,outcome="disputed",rating=2,note="The obstruction remains after inspection."))
        self.assertEqual(get("/officer/tactical",police)["points"][0]["case_id"],cid)
        self.assertEqual(get("/citizen/contributions",wallet)["points"],0)
        self.assertEqual(get("/officer/feedback-reviews",self.admin)[0]["state"],"pending")
