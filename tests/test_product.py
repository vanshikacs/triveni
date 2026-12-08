"""HTTP contract tests with isolated registries, sessions, cases and jury exercises."""
import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from server.main import app
from server.cases import connection
from server.intelligence import deterministic
from server.observations import reports,pin,distance
from server.provider_guard import observed,unavailable

class Product(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.officer=secrets.token_urlsafe(32)
        self.staff={"Authorization":"Bearer "+self.officer}
        self.tokens={name:secrets.token_urlsafe(32) for name in ("health","fire","police","municipal","auditor")}
        accounts={k:dict(token=v,department="TRV-"+("water-urban" if k=="auditor" else k),role="auditor" if k=="auditor" else
                      {"health":"medical_responder","fire":"fire_responder","police":"police_responder","municipal":"municipal_responder"}[k]) for k,v in self.tokens.items()}
        fixture=patch.dict(os.environ,dict(TRIVENI_DATA_DB=str(Path(tmp.name)/"product.sqlite3"),TRIVENI_OFFICER_TOKEN=self.officer,
            TRIVENI_REVIEWER_TOKEN=secrets.token_urlsafe(32),TRIVENI_DESK_ACCOUNTS=json.dumps(accounts),
            OPENAI_API_KEY="",ANTHROPIC_API_KEY="",TRIVENI_LLM_API_KEY="",AGORA_APP_CERTIFICATE="",AGORA_APP_ID=""))
        fixture.start()
        self.addCleanup(fixture.stop)
        self.client=self.enterContext(TestClient(app))
        self.owner={"X-Case-Token":secrets.token_urlsafe(32)}
    def complaint(self,text="A passenger is unconscious after an accident.",**extra):
        res=self.client.post("/api/cases",headers=self.owner,json=dict(request_id=str(uuid4()),text=text,
                              location_id="municipal_corporation-249234",**extra))
        self.assertLess(res.status_code,300,res.text)
        return "/api/cases/"+res.json()["id"]
    def test_closed_loop_jury_isolation(self):
        for scenario in ("civic","pipeline","emergency","correction","recognition"):
            with self.subTest(scenario=scenario):
                start=self.client.post("/api/jury/start",json={"scenario":scenario}).json()
                h={"X-Jury-Token":start["token"]}
                for n in range(start["total"]):
                    r=self.client.post("/api/jury/advance",headers=h,json={"step":n})
                    self.assertEqual(r.status_code,200,(scenario,n,r.text))
                    self.assertEqual(r.json()["step"],n+1)
                if scenario=="pipeline":self.assertEqual(sorted(r.json()["linked"]),[1,12])
                if scenario=="recognition":self.assertGreater(r.json()["recognition"]["points"],0)
                self.assertEqual(self.client.get("/api/jury/session",headers=h).json(),r.json())
                self.assertEqual(self.client.post("/api/jury/reset",headers=h).status_code,200)
                self.assertEqual(self.client.get("/api/jury/session",headers=h).status_code,404)
        with connection() as db:self.assertEqual(db.execute("SELECT count(*) FROM triage_cases").fetchone()[0],0)
    def test_coordination_session_and_roles(self):
        path=self.complaint()
        cid=path.split("/")[-1]
        sess=self.client.post("/api/staff/login",headers=self.staff,json={}).json()
        h={"Authorization":"Bearer "+sess["token"]}
        room=self.client.post(path+"/relay/join",headers=self.owner).json()
        action=path+"/relay/"+room["room"]
        self.assertEqual(self.client.get(action,headers=self.owner).status_code,403)
        mh={**self.owner,"X-Room-Token":room["token"]}
        self.assertEqual(self.client.post(action,headers=mh,json={"action":"media"}).status_code,503)
        self.assertEqual(self.client.post(action,headers=mh,json={"action":"message","note":"Two people are trapped."}).status_code,200)
        self.assertEqual(self.client.post(action,headers=mh,json={"action":"handover","note":"text"}).status_code,403)
        for name in ("health","fire","police","municipal"):
            with self.subTest(desk=name):
                res=self.client.post("/api/officer/cases/"+cid+"/assistance",headers=h,json={"department":"TRV-"+name,"reason":"Review this internal assistance request."})
                self.assertEqual(res.status_code,200,res.text)
                rid=res.json()["id"]
                self.assertEqual(self.client.post("/api/officer/assistance/"+rid,headers=h,json={"state":"acknowledged","reason":"Reviewed"}).status_code,403)
                rh={"Authorization":"Bearer "+self.tokens[name]}
                self.assertEqual(self.client.post("/api/officer/assistance/"+rid,headers=rh,json={"state":"acknowledged","reason":"Desk accepts review."}).status_code,200)
                joined=self.client.post(path+"/relay/join",headers=rh)
                self.assertEqual(joined.status_code,200,joined.text)
                self.assertEqual(joined.json()["room"],room["room"])
                rh["X-Room-Token"]=joined.json()["token"]
                self.assertEqual(self.client.get(action,headers=rh).json()["messages"][-1]["note"],"Two people are trapped.")
        self.assertEqual(self.client.get("/api/officer/reports.csv",headers=h).status_code,200)
        self.assertEqual(self.client.post(action,headers=mh,json={"action":"end"}).status_code,200)
        self.assertEqual(self.client.get(action,headers=mh).status_code,403)
        self.assertEqual(self.client.post("/api/staff/logout",headers=h).status_code,200)
        self.assertIn(self.client.get("/api/officer/insights",headers=h).status_code,(401,403))
    def test_account_recovery_and_sos(self):
        path=self.complaint("Please review the report from this site.",emergency=True)
        self.assertEqual(self.client.get(path,headers=self.owner).json()["current"]["urgency"],"P1")
        account={"alias":"demo_user","password":secrets.token_urlsafe(30)}
        self.assertEqual(self.client.post("/api/citizen/register",json=account).status_code,200)
        login=self.client.post("/api/citizen/login",json=account).json()
        auth={"Authorization":"Bearer "+login["token"]}
        wallet="/api/citizen/wallet/"+path.split("/")[-1]
        self.assertEqual(self.client.post(wallet,headers={**auth,**self.owner}).status_code,200)
        renewed=self.client.post("/api/citizen/login",json=account).json()["receipts"][0]
        self.assertEqual(self.client.get(path,headers={"X-Case-Token":renewed["token"]}).status_code,200)
        self.assertEqual(self.client.post("/api/citizen/logout",headers=auth).status_code,200)
        self.assertEqual(self.client.post(wallet,headers={**auth,**self.owner}).status_code,403)
        self.assertEqual(self.client.get("/api/recognition").status_code,200)
        self.assertEqual(self.client.get("/api/impact").json()["civic_incidents"],0)

    def test_safety_observations_and_provider_cooldown(self):
        text="Saaaans ruk rahi hai. Two people are here. No bleeding seen."
        d=deterministic(text,None)
        self.assertEqual(d.urgency,"P1")
        self.assertIsNone(d.suggested_department)
        self.assertIn("Saaaans ruk rahi hai",d.evidence)
        self.assertEqual(reports(text)["injury_observations"],["No bleeding seen"])
        self.assertEqual(reports(text)["people_affected_evidence"],["Two people are here"])
        self.assertIsNone(pin("Unverified road name"))
        self.assertGreater(distance(pin("GPS 26.85, 80.95"),pin("GPS 26.86, 80.95")),1000)
        endpoint=("fixture","model")
        for _ in range(3):observed(endpoint,True)
        self.assertTrue(unavailable(endpoint))
        observed(endpoint,False)
        self.assertFalse(unavailable(endpoint))

    def test_tactical_scope_exports_and_translation(self):
        path=self.complaint(location="GPS 26.85, 80.95 (reported accuracy ±35 m)")
        cid=path.split("/")[-1]
        desk="/api/officer/cases/"+cid
        self.assertEqual(self.client.post(desk+"/position",headers=self.staff,json=dict(lat=26.85,lon=80.95,accuracy_m=35)).status_code,200)
        layer=self.client.get("/api/officer/tactical",headers=self.staff).json()
        self.assertEqual(layer["points"][0]["accuracy_m"],35)
        self.assertEqual(len(layer["responders"]),1)
        other={"Authorization":"Bearer "+self.tokens["auditor"]}
        self.assertFalse(self.client.get("/api/officer/tactical",headers=other).json()["points"])
        with connection() as db:eid=db.execute("SELECT max(seq) FROM triage_log").fetchone()[0]
        selection=dict(kind="audit",ids=[str(eid)])
        self.assertEqual(self.client.post("/api/officer/export",headers=other,json=selection).status_code,404)
        self.assertEqual(self.client.post("/api/officer/export",headers=self.staff,json=selection).json()[0]["seq"],eid)
        joined=self.client.post(path+"/relay/join",headers=self.staff).json()
        room=path+"/relay/"+joined["room"]
        rh={**self.staff,"X-Room-Token":joined["token"]}
        self.assertEqual(self.client.post(room+"/draft",headers=rh,json=dict(source_event=0,target_language="hi")).status_code,503)
        self.assertEqual(self.client.post(room+"/agent",headers=rh,json=dict(action="start")).status_code,503)
        event=dict(action="interpret",source_event=0,target_language="hi",note="एक यात्री बेहोश है।")
        self.assertEqual(self.client.post(room,headers=rh,json=event).status_code,200)
        self.assertEqual(self.client.get(room,headers=rh).json()["messages"][-1]["translation"],event["note"])
        with connection(True) as db:db.execute("UPDATE relay_members SET expires=0 WHERE room=?",(joined["room"],))
        self.assertEqual(self.client.get(room,headers=rh).status_code,403)
