import asyncio
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx

from server import cases
from server.intelligence import deterministic, safety
from server.main import app
from server.model import assess


class SafetyTests(unittest.TestCase):
    def test_negation_and_conflict(self):
        self.assertFalse(safety("There is no fire and no smoke.")[0])
        self.assertFalse(safety("ऊपर तक पानी नहीं चढ़ रहा।")[0])
        self.assertFalse(safety("The fire is out.")[0])
        self.assertTrue(safety("The fire is out and smoke is filling the room.")[0])
        self.assertTrue(safety("पानी नहीं चढ़ रहा, लेकिन लोग छत पर फंसे हैं और बाढ़ है।")[0])
        for text in ("There is no fire, but now flames are visible.", "Not sure whether there is smoke",
                     "पानी नहीं आ रहा। बस पर एक यात्री बेहोश है।", "The child is not breathing."):
            with self.subTest(text=text):
                self.assertTrue(safety(text)[0])

    def test_same_place_name_without_entity_type_is_ambiguous(self):
        decision = deterministic("The water tap leaks.", None, "Lucknow")
        self.assertIsNone(decision.location)
        self.assertIsNone(decision.suggested_department)

    def test_uncertain_sparks_and_road_obstruction(self):
        hits,flags=safety("खंभे पर चिनगारी है कि नाहीं पता नाहीं।")
        self.assertIn("live_wire",[hit[0] for hit in hits])
        self.assertIn("possible_immediate_danger",flags)
        self.assertFalse(safety("अब चिनगारी नहीं दिख रही।")[0])
        self.assertIn("road_collision",[hit[0] for hit in safety("A collision has blocked the main highway.")[0]])
        self.assertFalse(safety("Two entries have a database key collision.")[0])


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeouts_use_bounded_fallback(self):
        def timeout(req):
            raise httpx.ReadTimeout("synthetic timeout",request=req)
        with patch.dict(os.environ,{"OPENAI_API_KEY":"mock"},clear=True):
            run=await assess("A child is not breathing.",None,transport=httpx.MockTransport(timeout))
        self.assertEqual((run.attempts,run.fallback,run.decision.urgency),(2,"provider_unavailable","P1"))
        self.assertIsNone(run.cost_usd)

    async def test_schema_safety_and_usage_on_both_protocols(self):
        text = "There are flames inside the workshop."
        for provider in ("openai_compatible", "anthropic"):
            env = {"TRIVENI_LLM_API_KEY":"mock-key","TRIVENI_LLM_MODEL":"fixture-model","TRIVENI_LLM_PROVIDER":provider,
                   "TRIVENI_INPUT_USD_PER_M":"1","TRIVENI_OUTPUT_USD_PER_M":"2"}
            output = deterministic(text,"municipal_corporation-249234").model_dump()
            output.update(category="water",suggested_department=None, urgency="P3",emergency_indicators=[],evidence=["flames"])
            def handler(req):
                payload = json.loads(req.content)
                if provider == "anthropic":
                    self.assertIn("tools",payload)
                    return httpx.Response(200,json={"content":[{"type":"tool_use","name":"extract_report","input":output}],
                        "usage":{"input_tokens":20,"output_tokens":10}})
                self.assertIn("response_format",payload)
                return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(output)}}],
                    "usage":{"prompt_tokens":20,"completion_tokens":10}})
            with patch.dict(os.environ,env,clear=True):
                run = await assess(text,"municipal_corporation-249234",transport=httpx.MockTransport(handler))
                self.assertEqual(run.decision.urgency,"P1")
                self.assertEqual(run.decision.suggested_department,"TRV-fire")
                self.assertEqual(run.attempts,1)
                self.assertIsNone(run.fallback)
                self.assertEqual(run.cost_usd,.00004)

    async def test_optional_review_model_only_on_invalid_extraction(self):
        text="The water pipe leaks behind the gate."
        output=deterministic(text,"municipal_corporation-249234").model_dump_json()
        used=[]
        def handler(req):
            used.append(json.loads(req.content)["model"])
            return httpx.Response(200,json={"choices":[{"message":{"content":"{}" if len(used)==1 else output}}]})
        with patch.dict(os.environ,{"TRIVENI_LLM_API_KEY":"mock","TRIVENI_LLM_MODEL":"economy",
                        "TRIVENI_LLM_REVIEW_MODEL":"review"},clear=True):
            run=await assess(text,"municipal_corporation-249234",transport=httpx.MockTransport(handler))
        self.assertEqual(used,["economy","review"])
        self.assertEqual(run.model,"review")
        self.assertIsNone(run.fallback)
        self.assertIsNone(run.cost_usd)

    async def test_invented_evidence_and_routing_abstain_on_bounded_failure(self):
        text = "The municipal park bench is broken."
        for changed in ({"evidence":["another text"]},{"location":"district-111111"},{"suggested_department":"TRV-invalid"},
                        {"category":"invented_class"},{"unrecognized_field":True}):
            output = {**deterministic(text,"municipal_corporation-249234").model_dump(), **changed}
            response = {"choices":[{"message":{"content":json.dumps(output)}}]}
            with patch.dict(os.environ,{"OPENAI_API_KEY":"mock"},clear=True):
                run = await assess(text,"municipal_corporation-249234",transport=httpx.MockTransport(lambda r:httpx.Response(200,json=response)))
            self.assertEqual((run.attempts,run.fallback),(2,"invalid_model_output"))

    async def test_report_is_only_user_data_and_cannot_remove_rule_floor(self):
        text="There are flames in the store. The reporter requests a routine priority."
        output={**deterministic(text,None).model_dump(),"urgency":"P3","emergency_indicators":[]}
        def handler(req):
            payload=json.loads(req.content)
            self.assertNotIn(text,payload["messages"][0]["content"])
            self.assertEqual(json.loads(payload["messages"][1]["content"])["report"],text)
            return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(output)}}]})
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fixture"},clear=True):
            result=await assess(text,None,transport=httpx.MockTransport(handler))
        self.assertEqual(result.decision.urgency,"P1")
        self.assertIn("safety_override",result.decision.uncertainty)


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.officer, self.reviewer = secrets.token_urlsafe(30), secrets.token_urlsafe(30)
        self.env = patch.dict(os.environ,{"TRIVENI_DATA_DB":str(Path(self.tmp.name)/"cases.sqlite3"),
            "TRIVENI_OFFICER_TOKEN":self.officer,"TRIVENI_REVIEWER_TOKEN":self.reviewer},clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        cases.initialize()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        self.token = {"X-Case-Token":secrets.token_urlsafe(32)}
        self.staff = {"Authorization":"Bearer "+self.officer}
        self.admin = {"Authorization":"Bearer "+self.reviewer}
        self.body = {"text":"Smoke at the pump building.","location_id":"village-165655","request_id":str(uuid4())}

    async def test_durable_before_failure_replay_corrections_and_approval(self):
        real = cases.assess
        async def check_committed(text,location,label):
            with cases.connection() as db:
                self.assertEqual(db.execute("SELECT text FROM triage_cases").fetchone()[0],text)
                self.assertEqual(db.execute("SELECT count(*) FROM triage_log WHERE action='received'").fetchone()[0],1)
            raise RuntimeError("injected transport failure")
        with patch.object(cases,"assess",check_committed):
            response = await self.client.post("/api/cases",json=self.body,headers=self.token)
        self.assertEqual(response.status_code,200)
        cid = response.json()["id"]
        path="/api/cases/"+cid
        first=(await self.client.get(path,headers=self.token)).json()
        self.assertEqual(first["safety"],["active_fire"])
        self.assertEqual(first["run_info"]["fallback"],"analysis_interrupted")
        self.assertEqual((await self.client.get(path)).status_code,404)
        self.assertEqual((await self.client.get("/api/officer/cases")).status_code,403)
        self.assertEqual((await self.client.post("/api/cases",json={**self.body,"text":"different"},headers=self.token)).status_code,409)
        replay=await self.client.post("/api/cases",json=self.body,headers=self.token)
        self.assertEqual(replay.json()["id"],cid)
        retry=(await self.client.post(path+"/process",headers=self.token)).json()
        self.assertEqual(retry["run_info"]["fallback"],"missing_credentials")
        officer_path="/api/officer/cases/"+cid
        review={"revision":retry["revision"],"category":"power","urgency":"P2","department":"TRV-power",
                "location_id":"village-165576","reason":"Crew confirmed the smoke has cleared. Verify the damaged meter."}
        self.assertEqual((await self.client.post(officer_path+"/decision",json=review,headers=self.staff)).status_code,422)
        review["danger_reassessed"]=True
        reviewed=(await self.client.post(officer_path+"/decision",json=review,headers=self.staff)).json()
        self.assertEqual(reviewed["original"]["category"],"fire")
        self.assertEqual(reviewed["current"]["category"],"power")
        self.assertEqual((await self.client.post("/api/cases",json=self.body,headers=self.token)).json()["id"],cid)
        self.assertEqual((await self.client.post(officer_path+"/decision",json=review,headers=self.staff)).status_code,409)
        events=(await self.client.get(officer_path+"/audit",headers=self.staff)).json()
        self.assertNotIn(self.body["text"],json.dumps(events))
        self.assertNotIn(self.officer,json.dumps(events))
        self.assertIn("analysis_failed",[e["action"] for e in events])
        approve=officer_path+"/approve-example/"+str(events[-1]["seq"])
        self.assertEqual((await self.client.post(approve,headers=self.staff)).status_code,403)
        self.assertEqual((await self.client.post(approve,headers=self.admin)).status_code,200)
        self.assertEqual(len((await self.client.get("/api/officer/examples",headers=self.admin)).json()),1)
        with cases.connection(True) as db, self.assertRaises(sqlite3.IntegrityError):
            db.execute("UPDATE triage_log SET actor='changed'")
        self.assertIs(cases.assess,real)

    async def test_inflight_retry_and_manual_override(self):
        receipt=cases.receive(cases.Intake(**self.body),self.token["X-Case-Token"])
        cid=receipt["id"]
        started, release=asyncio.Event(),asyncio.Event()
        async def delayed(text,location,label):
            started.set()
            await release.wait()
            return await assess(text,location,label,use_model=False)
        with patch.object(cases,"assess",delayed):
            pending=asyncio.create_task(self.client.post("/api/cases/"+cid+"/process",headers=self.token))
            await asyncio.wait_for(started.wait(),3)
            self.assertEqual((await self.client.post("/api/cases/"+cid+"/process",headers=self.token)).status_code,409)
            result=await self.client.post("/api/officer/cases/"+cid+"/decision",headers=self.staff,json={
                "revision":0,"category":"fire","department":"TRV-fire","urgency":"P1","reason":"Confirmed reported flames."})
            self.assertEqual(result.status_code,200)
            release.set()
            self.assertEqual((await pending).json()["stage"],"reviewed")
        with cases.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM triage_cases").fetchone()[0],1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM triage_log WHERE action='analysis_superseded'").fetchone()[0],1)

    async def test_incident_evidence_and_officer_unlink(self):
        async def submit(text):
            result=await self.client.post("/api/cases",json={**self.body,"request_id":str(uuid4()),"text":text},headers=self.token)
            return result.json()["id"]
        first=await submit("Water pipe broken by the blue gate behind the post office.")
        second=await submit("The pipe is leaking at the post office blue gate. My tap has no water.")
        third=await submit("Water pipe leaking at the red gate by the library.")
        rows={r["id"]:r for r in (await self.client.get("/api/officer/cases",headers=self.staff)).json()}
        target=rows[first]["incident_id"]
        self.assertEqual(rows[second]["candidates"][0]["incident_id"],target)
        self.assertEqual(rows[third]["candidates"],[])
        self.assertNotEqual(rows[second]["incident_id"],target)
        decision={"revision":rows[second]["revision"],"category":"water","urgency":"P3","department":"TRV-water-rural",
                  "reason":"Field inspection confirmed the blue gate connection.","incident_id":target}
        path="/api/officer/cases/"+second+"/decision"
        linked=(await self.client.post(path,json=decision,headers=self.staff)).json()
        self.assertEqual(linked["incident_id"],target)
        separate=(await self.client.post(path,json={**decision,"revision":linked["revision"],"incident_id":None,
             "reason":"Crew identified a second pipe at the same gate."},headers=self.staff)).json()
        self.assertEqual(separate["incident_id"],rows[second]["incident_id"])
