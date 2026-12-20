"""Independent citizens, scoped officer, private media, redacted trace and delivery boundaries."""
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
import httpx
from fastapi.testclient import TestClient
from server import cases,model,web_push
from server.intelligence import deterministic
from server.main import app

class LocalWorkflow(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.area="municipal_corporation-249234"
        headers=lambda:{"Authorization":"Bearer "+secrets.token_urlsafe(32)}
        self.admin,self.road,self.water=headers(),headers(),headers()
        self.enterContext(patch.dict(os.environ,TRIVENI_DATA_DB=str(Path(tmp)/"demo.db"),
            TRIVENI_REVIEWER_TOKEN=self.admin["Authorization"][7:],TRIVENI_LLM_API_KEY="",OPENAI_API_KEY="",
            TRIVENI_EMBEDDING_MODEL="",TRIVENI_VISION_ENABLED="",TRIVENI_WEB_PUSH_ENABLED="",TRIVENI_SMTP_HOST="",
            TRIVENI_DESK_ACCOUNTS=json.dumps({k:{"token":v["Authorization"][7:],"department":d,"location_ids":[self.area]}
                for k,v,d in [("roads",self.road,"TRV-roads"),("water",self.water,"TRV-water-urban")]})))
        self.c=self.enterContext(TestClient(app,client=(self._testMethodName,3123)))
        self.image=base64.b64encode(Path("data/jury-road-sample.jpg").read_bytes()).decode()
        self.a=self.account("reporter");self.b=self.account("neighbor");self.outer=self.account("elsewhere","village-165655")
        self.owner={"X-Case-Token":secrets.token_urlsafe(32)}

    def post(self,path,body,auth,status=200):
        r=self.c.post("/api"+path,json=body,headers=auth);self.assertEqual(r.status_code,status,r.text[:200]);return r.json()

    def get(self,path,auth,status=200):
        r=self.c.get("/api"+path,headers=auth);self.assertEqual(r.status_code,status,r.text[:180]);return r.json()

    def account(self,alias,locality=None):
        cred={"alias":alias,"password":secrets.token_urlsafe(20)}
        self.post("/citizen/register",cred,{})
        token=self.post("/citizen/login",cred,{})["token"]
        h={"Authorization":"Bearer "+token}
        self.post("/citizen/local/preferences",{"enabled":True,"locality":locality or self.area},h)
        return h

    def submit(self,share=True,text="Large pothole in the road near the public bus stop.",**extra):
        body={"request_id":str(uuid4()),"text":text,"share_local_issue":share,"location_id":self.area,"photo":self.image,**extra}
        hdr=self.a|self.owner
        cid=self.post("/cases/with-media",body,hdr)["id"]
        self.assertEqual(self.post("/cases/with-media",body,hdr)["id"],cid)
        return cid

    def test_scope_updates_and_audit(self):
        cid=self.submit()
        inbox=self.get("/citizen/local",self.b)
        self.assertEqual(inbox["unread"],1)
        n=inbox["items"][0];path="/citizen/local/issues/"+n["issue"]
        for h in (self.a,self.outer):
            self.assertEqual(self.get("/citizen/local",h)["unread"],0)
            self.get(path,h,404)
        self.get("/cases/"+cid,self.b,404);self.get("/officer/cases/"+cid+"/local",self.water,404)
        self.get(path+"/photo",self.b,404)
        snapshot=self.get(path,self.b)
        for private in (cid,"bus stop","reporter","neighbor","X-Case-Token"):self.assertNotIn(private,json.dumps(snapshot))
        body={"revision":0,"kind":"dispute","comment":"I think it is a different road.","photo":self.image}
        self.post(path+"/contribution",body,self.b);self.post(path+"/contribution",body,self.b)
        self.post(path+"/contribution",{**body,"comment":"Outdated form"},self.b,409)
        self.post(path+"/contribution",body,self.outer,404)
        staffpath="/officer/cases/"+cid+"/local"
        officer=self.get(staffpath,self.road)
        self.assertEqual(len(officer["contributions"]),1)
        entry=officer["contributions"][0]
        self.assertEqual(entry["kind"],"dispute")
        for h,status in ((self.road,200),(self.water,404),(self.b,403)):
            self.assertEqual(self.c.get("/api"+staffpath+"/evidence/"+str(entry["id"]),headers=h).status_code,status)
        self.post(staffpath+"/moderate",{"action":"flagged","reason":"Requested location check.","contribution":entry["id"],"revision":1},self.road)
        self.post(path+"/contribution",{**body,"revision":2,"withdraw":True},self.b)
        self.assertEqual(self.get(path,self.b)["mine"]["state"],"withdrawn")
        self.post(path+"/contribution",{"revision":3,"kind":"information","comment":"The road edge is damaged."},self.b)
        self.post(staffpath+"/moderate",{"action":"approve_photo","reason":"Inspected scene for identifying details."},self.road)
        self.assertEqual(self.c.get("/api"+path+"/photo",headers=self.b).headers["content-type"],"image/jpeg")
        self.post("/officer/cases/"+cid+"/action",{"revision":0,"action":"accept","note":"Accepted for road inspection."},self.road)
        self.assertEqual(self.get(path,self.b)["status"],"acknowledged")
        self.assertEqual(self.get("/citizen/local",self.b)["unread"],2)
        self.post("/citizen/local/notices/"+str(n["id"]),{"seen":True},self.b)
        self.assertEqual(self.get("/citizen/local",self.b)["unread"],1)
        trace=self.get("/state/database/receipt?case_id="+cid,self.admin)
        self.assertEqual(len(trace["local_notices"]),2);self.assertEqual(trace["community"][0]["kind"],"information")
        self.assertEqual(trace["intake_photo"]["analysis"],"officer_review")
        self.post("/citizen/local/preferences",{"enabled":False,"locality":self.area},self.b)
        self.get(path,self.b,404);self.get(path+"/photo",self.b,404)
        self.assertEqual(self.get("/citizen/local",self.b)["items"],[])
        with cases.connection() as db:self.assertEqual(db.execute("SELECT count(*) FROM triage_cases").fetchone()[0],1)

    def test_private_reports_failure_and_reclassification(self):
        self.submit(False);self.submit(True,"A live wire is sparking on the road.",emergency=True)
        self.assertFalse(self.get("/citizen/local",self.b)["items"])
        with patch("server.cases.assess",side_effect=RuntimeError("interrupted")):
            cid=self.submit()
        case=self.get("/cases/"+cid,self.owner)
        self.assertEqual(case["run_info"]["fallback"],"analysis_interrupted")
        n=self.get("/citizen/local",self.b)["items"][0]
        self.post("/officer/cases/"+cid+"/decision",{"revision":case["revision"],"category":"water","urgency":"P3",
            "department":"TRV-water-urban","location_id":self.area,"reason":"Confirmed damaged water main"},self.admin)
        self.get("/officer/cases/"+cid+"/local",self.road,404)
        self.post("/officer/cases/"+cid+"/local/moderate",{"action":"hold","reason":"Potentially private matter"},self.water)
        self.get("/citizen/local/issues/"+n["issue"],self.b,404)
        self.assertEqual(self.get("/citizen/local",self.b)["unread"],0)

    def test_push_queue_and_opt_out(self):
        with patch.dict(os.environ,TRIVENI_WEB_PUSH_ENABLED="1",TRIVENI_VAPID_SUBJECT="mailto:demo@example.invalid",
                        TRIVENI_VAPID_PUBLIC_KEY="test",TRIVENI_VAPID_PRIVATE_KEY="test"):
            body={"endpoint":"https://fcm.googleapis.com/fcm/send/synthetic","keys":{
                "auth":base64.urlsafe_b64encode(os.urandom(16)).decode(),"p256dh":base64.urlsafe_b64encode(os.urandom(65)).decode()}}
            self.post("/citizen/local/push",{**body,"endpoint":"https://example.invalid/push"},self.b,422)
            self.post("/citizen/local/push",body,self.b)
            with patch("server.web_push.webpush") as sender:
                sender.return_value.status_code=201
                self.submit()
                web_push.deliver_one()
                self.assertEqual(sender.call_count,1)
                with cases.connection() as db:self.assertEqual(db.execute("SELECT state FROM local_push_jobs").fetchone()[0],"provider_accepted")
                self.post("/citizen/logout",{},self.b)
                with cases.connection() as db:self.assertEqual(db.execute("SELECT count(*) FROM local_push_devices").fetchone()[0],0)

    def test_clarification_repair_recognition_and_reopening(self):
        cid=self.submit()
        issue=self.get("/citizen/local",self.b)["items"][0]["issue"]
        path="/citizen/local/issues/"+issue
        staffpath="/officer/cases/"+cid
        def act(kind,**extra):
            w=self.get("/cases/"+cid+"/timeline",self.owner)["work"]
            return self.post(staffpath+"/action",{"revision":w["revision"],"action":kind,"note":"Road inspection and follow-up.",**extra},self.road)
        act("clarify")
        self.post("/cases/"+cid+"/communications",{"channel":"private","note":"It is next to the public bus stop."},self.owner)
        self.assertIn("public bus stop",json.dumps(self.get("/cases/"+cid+"/communications",self.road)))
        self.assertNotIn("public bus stop",json.dumps(self.get(path,self.b)))
        self.post(path+"/contribution",{"revision":0,"kind":"dispute","comment":"Damage is on the other carriageway."},self.b)
        entry=self.get(staffpath+"/local",self.road)["contributions"][0]
        m={"reason":"Officer checked the correct carriageway in the field.","contribution":entry["id"],"revision":1}
        self.post(staffpath+"/local/moderate",{**m,"action":"reviewed"},self.road)
        m.update(revision=2,action="recognize")
        self.post(staffpath+"/local/moderate",m,self.admin,409)
        act("accept");act("progress")
        eid=self.post("/cases/"+cid+"/evidence",{"caption":"Repaired the road surface and confirmed level finish."},self.road)["id"]
        act("resolve",evidence_id=eid)
        self.assertEqual(self.get(path,self.b)["status"],"awaiting_feedback")
        self.post("/cases/"+cid+"/feedback",{"cycle":1,"outcome":"confirmed","rating":5},self.owner)
        self.post(staffpath+"/local/moderate",m,self.admin)
        self.post(staffpath+"/local/moderate",m,self.admin)
        score=self.get("/citizen/contributions",self.b)
        self.assertEqual(score["points"],1);self.assertNotIn(cid,json.dumps(score))
        self.post("/cases/"+cid+"/feedback",{"cycle":1,"outcome":"disputed","rating":2,"note":"Surface has sunk again."},self.owner)
        self.assertEqual(self.get(path,self.b)["status"],"reopened")
        self.assertEqual(self.get("/citizen/contributions",self.b)["points"],0)

    def test_receipt_push_uses_owner_device_for_private_case(self):
        with patch.dict(os.environ,TRIVENI_WEB_PUSH_ENABLED="1",TRIVENI_VAPID_SUBJECT="mailto:demo@example.invalid",
                        TRIVENI_VAPID_PUBLIC_KEY="test",TRIVENI_VAPID_PRIVATE_KEY="test"),patch("server.web_push.webpush") as sender:
            sender.return_value.status_code=201
            for auth,suffix in ((self.a,"owner"),(self.b,"neighbor")):
                endpoint="https://fcm.googleapis.com/fcm/send/"+suffix
                keys={k:base64.urlsafe_b64encode(os.urandom(n)).decode() for k,n in (("auth",16),("p256dh",65))}
                self.post("/citizen/local/push",{"endpoint":endpoint,"keys":keys},auth)
            endpoint="https://fcm.googleapis.com/fcm/send/owner"
            self.assertFalse(self.post("/citizen/local/push/status",{"endpoint":endpoint},self.b)["subscribed"])
            self.post("/citizen/local/push/remove",{"endpoint":endpoint},self.b)
            self.assertTrue(self.post("/citizen/local/push/status",{"endpoint":endpoint},self.a)["subscribed"])
            cid=self.submit(False)
            self.post("/officer/cases/"+cid+"/action",{"revision":0,"action":"accept","note":"Road inspection approved."},self.road)
            web_push.deliver_one()
            self.assertEqual(sender.call_count,1)
            sub,payload=sender.call_args.args
            self.assertEqual(sub["endpoint"],endpoint)
            self.assertEqual(json.loads(payload)["receipt"],cid)
            self.assertFalse(web_push.deliver_one())
            trace=self.get("/state/database/receipt?case_id="+cid,self.admin)
            self.assertEqual(trace["push_events"][0]["state"],"provider_accepted")
            self.assertNotIn(endpoint,json.dumps(trace))
            self.post("/citizen/local/push/remove",{"endpoint":endpoint},self.a)
            self.assertFalse(self.post("/citizen/local/push/status",{"endpoint":endpoint},self.a)["subscribed"])

class VisionAdapter(unittest.IsolatedAsyncioTestCase):
    async def test_grounded_multimodal_contract(self):
        text="Road has a pothole."
        loc="municipal_corporation-249234"
        value=deterministic(text,loc).model_dump()|{"observations":["uneven road surface"],"local_summary":"Possible road surface damage."}
        def reply(request):
            payload=json.loads(request.content)
            self.assertTrue(payload["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
            return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(value)}}]})
        with patch.dict(os.environ,TRIVENI_LLM_PROVIDER="openai_compatible",TRIVENI_LLM_BASE_URL="https://example.invalid/v1",TRIVENI_LLM_API_KEY="synthetic"):
            run=await model.assess(text,loc,photo=Path("data/jury-road-sample.jpg").read_bytes(),transport=httpx.MockTransport(reply))
        self.assertIsNone(run.fallback);self.assertEqual(run.decision.observations,["uneven road surface"])
