"""Cross-role acceptance against a disposable SQLite file and the canonical HTTP API."""
import asyncio
import base64
import io
import json
import os
import secrets
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from server import cases
from server.main import app


class PilotAcceptance(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.admin = {"Authorization":"Bearer "+secrets.token_urlsafe(32)}
        self.desk = {"Authorization":"Bearer "+secrets.token_urlsafe(32)}
        self.owner = {"X-Case-Token":secrets.token_urlsafe(32)}
        self.creds = {"alias":"pilot_citizen","password":secrets.token_urlsafe(20)}
        self.place = "municipal_corporation-249234"
        self.enterContext(patch.dict(os.environ,TRIVENI_DATA_DB=str(tmp/"pilot.db"),
            TRIVENI_REVIEWER_TOKEN=self.admin["Authorization"][7:],OPENAI_API_KEY="",TRIVENI_LLM_API_KEY="",
            ANTHROPIC_API_KEY="",TWILIO_ACCOUNT_SID="",TRIVENI_SMTP_HOST="",TRIVENI_EMBEDDING_MODEL="",
            TRIVENI_DESK_ACCOUNTS=json.dumps({"water":{"token":self.desk["Authorization"][7:],
                    "department":"TRV-water-urban","location_ids":[self.place]}})))
        self.client=self.enterContext(TestClient(app,client=(self._testMethodName,12345)))

    def post(self,path,body=None,headers=None,status=200):
        response=self.client.post("/api"+path,json=body,headers=headers)
        self.assertEqual(response.status_code,status,response.text[:180])
        return response.json()

    def login(self):
        session=self.post("/citizen/login",self.creds)
        return {"Authorization":"Bearer "+session["token"]}

    def test_account_case_recovery_and_read_only_trace(self):
        code=self.post("/citizen/register",self.creds)["recovery_code"]
        auth=self.login()
        self.assertEqual(self.post("/citizen/receipts",{},auth)["receipts"],[])
        body={"request_id":str(uuid4()),"text":"पानी की पाइप टूट गई है।","location_id":self.place,"preferred_language":"hi"}
        self.post("/cases",body,{**self.owner,"Authorization":"Bearer expired"},403)
        hdr={**self.owner,**auth}
        cid=self.post("/cases",body,hdr)["id"]
        self.assertEqual(self.post("/cases",body,hdr)["id"],cid)
        self.assertIn(cid,[r["id"] for r in self.client.get("/api/officer/cases",headers=self.desk).json()])
        endpoint="/api/state/database"
        for headers in (self.desk,auth,{},self.owner):
            self.assertEqual(self.client.get(endpoint,headers=headers).status_code,403)
            self.assertEqual(self.client.get(endpoint+"/receipt",params={"case_id":cid},headers=headers).status_code,403)
        overview=self.client.get(endpoint,headers=self.admin).json()
        self.assertEqual(self.client.get("/api/ready").json(),{"ready":True})
        self.assertEqual(overview["totals"]["department_accounts"],1)
        traced=self.client.get(endpoint+"/receipt",params={"case_id":cid},headers=self.admin).json()
        self.assertEqual(overview["totals"]["registered_citizens"],1)
        self.assertEqual(overview["totals"]["pending_complaints"],1)
        self.assertEqual(overview["registrations"][0]["reference"],traced["citizen"])
        self.assertEqual(traced["items"][0]["department"],"TRV-water-urban")
        self.assertEqual(sum(e["action"]=="receipt_linked" for e in traced["history"]),1)
        def act(action,revision,**fields):
            self.post("/officer/cases/"+cid+"/action",{"action":action,"revision":revision,
                      "note":"Inspection and repair of the reported pipe.",**fields},self.desk)
        act("assign",0,assignee="Pilot water desk")
        act("progress",1)
        evidence=self.post("/cases/"+cid+"/evidence",{"caption":"New joint installed and pressure checked on site."},self.desk)
        act("resolve",2,evidence_id=evidence["id"])
        self.assertEqual(self.client.get("/api/cases/"+cid+"/timeline",headers=self.owner).json()["case_status"],"awaiting_feedback")
        self.post("/cases/"+cid+"/feedback",{"cycle":1,"outcome":"confirmed","rating":4},self.owner)
        self.assertEqual(self.client.get(endpoint,headers=self.admin).json()["totals"]["resolved_complaints"],1)
        self.post("/cases/"+cid+"/feedback",{"cycle":1,"outcome":"disputed","rating":2,"note":"The pipe is leaking again."},self.owner)
        reopened=self.client.get(endpoint+"/receipt",params={"case_id":cid},headers=self.admin).json()
        self.assertEqual(reopened["items"][0]["work_status"],"reopened")
        self.assertEqual(reopened["feedback"][0]["outcome"],"disputed")
        for private in (self.creds["alias"],self.creds["password"],code,self.owner["X-Case-Token"],body["text"]):
            self.assertNotIn(private,json.dumps([overview,traced],ensure_ascii=False))
        def grant(session):
            return {"X-Case-Token":self.post("/citizen/receipts",{},session)["receipts"][0]["token"]}
        a=grant(auth)
        another=self.login()
        b=grant(another)
        path="/api/cases/"+cid
        self.post("/citizen/logout",{},auth)
        self.assertEqual(self.client.get(path,headers=a).status_code,404)
        self.assertEqual(self.client.get(path,headers=b).status_code,200)
        new_password=secrets.token_urlsafe(20)
        reset={**self.creds,"password":new_password,"recovery_code":code}
        self.assertNotEqual(self.post("/citizen/recover",reset)["recovery_code"],code)
        self.post("/citizen/recover",reset,status=403)
        self.post("/citizen/login",self.creds,status=403)
        self.assertEqual(self.client.get(path,headers=b).status_code,404)
        self.creds["password"]=new_password
        self.assertEqual(self.client.get(path,headers=grant(self.login())).status_code,200)

    def test_media_provenance_and_atomic_replay(self):
        audio=io.BytesIO()
        with wave.open(audio,"wb") as f:
            f.setparams((1,2,8000,80,"NONE","NONE"));f.writeframes(bytes(160))
        photo=io.BytesIO()
        Image.new("RGB",(4,4)).save(photo,format="PNG")
        body={"request_id":str(uuid4()),"text":"Pipe outside the library is leaking.","location_id":self.place,
              "source":{"method":"recording","original_transcript":"pipe leaking","location_source":"manual"},
              "photo":base64.b64encode(photo.getvalue()).decode(),
              "recording":{"mime":"audio/wav","content":base64.b64encode(audio.getvalue()).decode()}}
        self.post("/cases/with-media",{**body,"recording":{**body["recording"],"mime":"audio/ogg"}},self.owner,422)
        with cases.connection() as db:self.assertEqual(db.execute("SELECT count(*) FROM triage_cases").fetchone()[0],0)
        cid=self.post("/cases/with-media",body,self.owner)["id"]
        self.post("/cases/with-media",body,self.owner)
        self.post("/cases/with-media",{**body,"source":{"method":"text"}},self.owner,409)
        path="/api/cases/"+cid
        detail=self.client.get(path+"/timeline",headers=self.owner).json()
        self.assertEqual(len(detail["evidence"]),1)
        self.assertEqual(detail["intake_source"]["original_transcript"],"pipe leaking")
        event=detail["intake_source"]["audio_event"]
        media=path+f"/communications/{event}/media"
        self.assertEqual(self.client.get(media,headers=self.owner).content,audio.getvalue())
        self.assertEqual(self.client.get(media,headers=self.desk).status_code,200)
        self.assertEqual(self.client.get(media).status_code,404)
        with cases.connection() as db:self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())

    def test_incident_proposal_respects_time_asset_and_jurisdiction(self):
        def submit(text,area):
            return self.post("/cases",{"request_id":str(uuid4()),"text":text,"location_id":area},
                             {"X-Case-Token":secrets.token_urlsafe(32)})["id"]
        text="Broken water pipe at the blue gate behind the post office."
        original=submit(text,self.place)
        distant=submit(text,"village-165576")
        different=submit("Damaged electric pole at the blue gate behind the post office.",self.place)
        with cases.connection(True) as db:
            db.execute("UPDATE triage_cases SET received=? WHERE id=?",(time.time()-80*3600,original))
        renewed=submit(text,self.place)
        same=submit(text,self.place)
        rows={r["id"]:r for r in self.client.get("/api/officer/cases",headers=self.admin).json()}
        for cid in (distant,different,renewed):
            self.assertFalse(rows[cid]["candidates"])
        self.assertEqual([item["incident_id"] for item in rows[same]["candidates"]],[rows[renewed]["incident_id"]])
        self.assertNotEqual(rows[renewed]["incident_id"],rows[same]["incident_id"])

    def test_interrupted_processing_and_legacy_migration(self):
        receipt=cases.receive(cases.Intake(request_id=uuid4(),text="Pipe leaking at library"),self.owner["X-Case-Token"])
        cid=receipt["id"]
        with cases.connection(True) as db:
            db.execute("UPDATE triage_cases SET stage='processing',lease='interrupted',lease_until=? WHERE id=?",(time.time()-10,cid))
            db.execute("DROP TRIGGER citizen_registration")
            db.execute("INSERT INTO citizen_accounts VALUES('older_account',?,?)",(bytes(16),bytes(32)))
            db.execute("DELETE FROM schema_versions WHERE version=16")
        cases.initialize()
        cases.initialize()
        asyncio.run(cases.recover_pending())
        asyncio.run(cases.recover_pending())
        with cases.connection() as db:
            self.assertEqual(db.execute("SELECT stage FROM triage_cases WHERE id=?",(cid,)).fetchone()[0],"fallback_review")
            old=db.execute("SELECT reference,registered_at FROM citizen_identity WHERE alias='older_account'").fetchone()
            self.assertTrue(old["reference"].startswith("CU-"))
            self.assertIsNone(old["registered_at"])
            self.assertEqual(db.execute("SELECT count(*) FROM triage_log WHERE action='analysis_started'").fetchone()[0],1)
