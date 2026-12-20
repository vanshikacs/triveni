import os
from pathlib import Path
import secrets
import tempfile
import time
from types import SimpleNamespace
import unittest
from uuid import uuid4
from unittest.mock import patch
import json

import httpx
from fastapi.testclient import TestClient
from server import cases,model
from server.main import app


class PresentationAccess(unittest.TestCase):
    def test_pending_intake_short_citizen_session_and_department_isolation(self):
        central,roads,gate=(secrets.token_urlsafe(40) for _ in range(3))
        env={"TRIVENI_OFFICER_TOKEN":central,"TRIVENI_CENTRAL_INTAKE":"1","TRIVENI_PRESENTATION_ENABLED":"0",
             "TRIVENI_DESK_ACCOUNTS":json.dumps({"roads":{"department":"TRV-roads","token":roads}})}
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,env|{"TRIVENI_DATA_DB":str(Path(folder)/"tenant.sqlite3")}),TestClient(app) as client:
            account={"alias":"ab","password":"2496"}
            self.assertEqual(client.post("/api/citizen/register",json=account).status_code,422)
            with patch.object(app.state,"presentation",SimpleNamespace(pin="84931",officer=central,gateway=gate),create=True):
                client.headers["x-triveni-gateway"]=gate
                client.post("/api/citizen/register",json=account).raise_for_status()
                login=client.post("/api/citizen/login",json=account|{"remember_device":True})
                self.assertIn("HttpOnly",login.headers["set-cookie"])
                self.assertIn("Path=/presentation/api/citizen",login.headers["set-cookie"])
                citizen="Bearer "+login.json()["token"]
                result=cases.receive(cases.WebIntake(request_id=uuid4(),text="Please review this issue"),secrets.token_urlsafe(40),citizen,channel="web")
                self.assertEqual(result["stage"],"received")
                cid=result["id"]
                headers={"Authorization":"Bearer "+central}
                queue=client.get("/api/officer/incidents",headers=headers).json()
                self.assertTrue(any(cid in r["cases"] and r["department"] is None for r in queue))
                feed=client.get("/api/officer/notice-feed",headers=headers).json()["items"]
                self.assertEqual(sum(n["case_id"]==cid and n["event"]=="received" for n in feed),1)
                self.assertEqual(client.get("/api/officer/incidents",headers={"Authorization":"Bearer "+roads}).json(),[])
                self.assertEqual(client.get("/api/state/database",headers=headers).status_code,403)
                client.post("/api/citizen/logout",headers={"Authorization":citizen}).raise_for_status()
                self.assertEqual(client.get("/api/citizen/profile",headers={"Authorization":citizen}).status_code,403)

    def test_pin_requires_isolated_worker_and_gateway_and_expires(self):
        pin=str(10000+secrets.randbelow(90000))
        key,gate=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,TRIVENI_DATA_DB=str(Path(folder)/"test.sqlite3"),
                TRIVENI_PRESENTATION_ENABLED="0",TRIVENI_JURY_ACCESS_TOKEN="",TRIVENI_DESK_ACCOUNTS=json.dumps(
                    {"roads_officer":{"department":"TRV-roads","token":key,"location_ids":["municipal_corporation-249234"]}})),TestClient(app,client=("protected-pin-test",4111)) as client:
            headers={"Authorization":"Bearer "+pin}
            self.assertEqual(client.post("/api/staff/login",headers=headers).status_code,403)
            with patch.object(app.state,"presentation",SimpleNamespace(pin=pin,officer=key,gateway=gate),create=True):
                self.assertEqual(client.post("/api/staff/login",headers=headers).status_code,403)
                headers["x-triveni-gateway"]=gate
                staff=client.post("/api/staff/login",headers=headers).raise_for_status().json()
                self.assertEqual(staff["department"],"TRV-roads")
                self.assertEqual(staff["profile"],"department_officer")
                self.assertLessEqual(staff["expires"]-time.time(),3600)
                self.assertEqual(client.get("/api/officer/session",headers=headers).status_code,403)
                headers["Authorization"]="Bearer "+staff["token"]
                self.assertEqual(client.get("/api/state/database",headers=headers).status_code,403)
                with cases.connection(True) as db:
                    db.execute("UPDATE staff_sessions SET expires=0 WHERE hash=?",(cases.digest(staff["token"]),))
                self.assertEqual(client.get("/api/officer/session",headers=headers).status_code,403)
                statuses=[client.post("/api/staff/login",headers=headers).status_code for _ in range(13)]
                self.assertIn(429,statuses)


class ProviderDiagnostics(unittest.IsolatedAsyncioTestCase):
    async def test_explicit_quota_error_abstains_without_retry(self):
        with patch.dict(os.environ,TRIVENI_LLM_API_KEY="test",TRIVENI_LLM_PROVIDER="openai_compatible"):
            run=await model.assess("Road is damaged.",None,transport=httpx.MockTransport(
                lambda request:httpx.Response(429,json={"error":{"code":"insufficient_quota","message":"private details"}})))
        self.assertEqual((run.attempts,run.fallback,run.provider_error_code),(1,"provider_http_429","insufficient_quota"))
        self.assertNotIn("private details",json.dumps(run.audit()))
