"""Exercise new command-center, channel, child-ticket and quarterly workflows in disposable stores."""
import os
import secrets
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from server.main import app

class Workspaces(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.token=secrets.token_hex(24)
        self.headers={"Authorization":"Bearer "+self.token}
        self.owner={"X-Case-Token":secrets.token_hex(24)}
        self.enterContext(patch.dict(os.environ,TRIVENI_DATA_DB=str(Path(tmp)/"cases.sqlite3"),
            TRIVENI_REVIEWER_TOKEN=self.token,TRIVENI_DESK_ACCOUNTS="{}",TRIVENI_LLM_API_KEY="",OPENAI_API_KEY="",
            TRIVENI_STT_API_KEY="",META_APP_SECRET="",TWILIO_AUTH_TOKEN=""))
        self.c=self.enterContext(TestClient(app,client=("command-center-test-"+self._testMethodName,50001)))
    def report(self,text):
        res=self.c.post("/api/cases",headers=self.owner,json={"request_id":str(uuid4()),"text":text,
                "location_id":"municipal_corporation-249234","location":"GPS 26.85, 80.95 (reported accuracy ±8 m)"})
        self.assertEqual(res.status_code,200,res.text)
        return res.json()["id"]

    def test_split_and_scoped_dashboard(self):
        cid=self.report("The road is broken; the water pipe leaks; the streetlight is not working.")
        url="/api/cases/"+cid
        d=self.c.get(url+"/timeline",headers=self.owner).json()
        self.assertEqual({c["category"] for c in d["children"]},{"road","water","streetlight"})
        self.assertEqual(d["case_status"],"child_tickets_in_progress")
        self.assertEqual(self.c.get("/api/officer/command-center").status_code,403)
        rows=self.c.get("/api/officer/command-center",headers=self.headers).json()["incidents"]
        self.assertEqual(len(rows),3)
        child=d["children"][0]["id"]
        result=self.c.post("/api/officer/cases/"+child+"/action",headers=self.headers,json={"revision":0,"action":"assign","assignee":"Demo desk","note":"Review assigned."})
        self.assertEqual(result.status_code,200,result.text)
        record=self.c.get("/api/officer/command-center/"+child,headers=self.headers).json()
        self.assertEqual(record["work"]["assignee"],"Demo desk")
        self.assertTrue(record["audit"])
        self.assertEqual(self.c.get("/api/cases/"+child+"/timeline",headers=self.owner).status_code,200)
        self.assertEqual(self.c.get("/api/cases/"+child+"/timeline",headers={"X-Case-Token":"x"*40}).status_code,404)
        self.assertEqual(self.c.post("/api/officer/cases/"+cid+"/action",headers=self.headers,json={"action":"resolve","note":"Test completion","revision":0}).status_code,409)

    def test_signed_channels_and_private_exercise(self):
        for channel in ("telephone","whatsapp"):
            def turn(message,key=None):
                r=self.c.post("/api/janvaani/exercise",headers=self.owner,json={"channel":channel,"message":message,"event_id":key or str(uuid4())})
                self.assertEqual(r.status_code,200,r.text);return r.json()
            self.assertEqual(turn("The streetlight is broken near the market")["state"],"confirm")
            key=str(uuid4());a=turn("1",key)
            self.assertEqual(a,turn("1",key));self.assertIn(a["case_id"],turn("2")["reply"])
            self.assertEqual(turn("There is now smoke nearby.")["state"],"registered")
            self.assertEqual(self.c.get("/api/cases/"+a["case_id"],headers=self.owner).status_code,404)
        self.assertEqual(self.c.get("/api/officer/command-center",headers=self.headers).json()["incidents"],[])
        self.assertEqual(self.c.post("/api/janvaani/transcribe",headers={"Content-Type":"audio/webm"},content=b"test").status_code,503)
        with patch.dict(os.environ,META_APP_SECRET="test-signature-secret"):
            self.assertEqual(self.c.post("/api/janvaani/whatsapp",json={"entry":[]}).status_code,403)

    def test_assignment_notification_and_ack(self):
        from server.notifications import deliver
        pending=self.report("The water pipe is broken near the school.")
        unassigned=self.c.get("/api/officer/notifications",headers=self.headers).json()[0]
        self.assertEqual((unassigned["case_id"],unassigned["department"],unassigned["state"]),(pending,None,"in_app_only"))
        cid=self.report("Water leaking at the library gate.")
        with patch.dict(os.environ,TRIVENI_SMTP_HOST=""):
            while deliver():pass
        notices=self.c.get("/api/officer/notifications",headers=self.headers).json()
        item=next(n for n in notices if n["case_id"]==cid)
        self.assertEqual(item["state"],"awaiting_email_configuration")
        path="/api/officer/notifications/"+str(item["id"])+"/ack"
        self.assertEqual(self.c.post(path,headers=self.headers,json={}).status_code,200)
        self.assertTrue(self.c.get("/api/officer/notifications",headers=self.headers).json()[0]["ack"])

    def test_signed_telephone_and_media_adapters(self):
        import asyncio, base64, hashlib, hmac, io
        from urllib.parse import urlencode
        import httpx
        from PIL import Image
        from server import channel_media, janvaani
        key="test-key-for-channel-identities-000001"
        webhook="https://triveni.example/api/janvaani/telephone"
        with patch.dict(os.environ,TWILIO_AUTH_TOKEN="test-auth",TRIVENI_CHANNEL_SECRET=key,TRIVENI_TWILIO_WEBHOOK_URL=webhook):
            def call(message):
                data={"From":"fixture-caller","CallSid":"fixture-call","SpeechResult":message}
                canonical=webhook+"".join(k+data[k] for k in sorted(data))
                signature=base64.b64encode(hmac.new(b"test-auth",canonical.encode(),hashlib.sha1).digest()).decode()
                return self.c.post("/api/janvaani/telephone",content=urlencode(data),headers={"X-Twilio-Signature":signature})
            self.assertIn("press 1",call("The road is broken").text)
            confirmed=call("yes");self.assertEqual(confirmed.status_code,200,confirmed.text)
            self.assertIn("Complaint registered.",confirmed.text);self.assertIn("Case TC-",call("2").text)
        png=io.BytesIO();Image.new("RGB",(4,4)).save(png,format="PNG")
        async def verify():
            def provider(req):
                if req.url.host=="graph.facebook.com":return httpx.Response(200,json={"url":"https://lookaside.fbsbx.com/test","file_size":len(png.getvalue()),"mime_type":"image/png"})
                return httpx.Response(200,content=png.getvalue())
            async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
                who="fixture-whatsapp"
                await channel_media.incoming_media(client,"v-test","fixture",key,{"type":"location","from":who,"id":"loc","location":{"latitude":26.85,"longitude":80.95}})
                draft=await channel_media.incoming_media(client,"v-test","fixture",key,{"type":"image","from":who,"id":"msg","image":{"id":"123","caption":"Streetlight is broken near the school."}})
                self.assertEqual(draft["state"],"confirm")
                saved=await janvaani.conversation("whatsapp",who,key,"yes","confirm")
                cid=saved["case_id"]
                result=self.c.get("/api/officer/command-center/"+cid,headers=self.headers).json()
                self.assertIn("26.85",result["location"])
                self.assertEqual(len(result["evidence"]),1)
        asyncio.run(verify())

    def test_private_jury_scenarios(self):
        for scenario in ("splitting","inspection","channels"):
            view=self.c.post("/api/jury/start",json={"scenario":scenario}).json()
            h={"X-Jury-Token":view["token"]}
            for step in range(view["total"]):
                res=self.c.post("/api/jury/advance",headers=h,json={"step":step})
                self.assertEqual(res.status_code,200,(scenario,step,res.text))
                view=res.json()
            self.assertEqual(view["step"],view["total"])
            if scenario=="splitting":self.assertEqual(len(view["messages"]),3)
            if scenario=="channels":self.assertIn("Case TC-",view["messages"][-1])
        self.assertEqual(self.c.get("/api/officer/command-center",headers=self.headers).json()["incidents"],[])

    def test_verification_appeal_and_inspection(self):
        c1=self.report("Water pipe leaks near the market. Buy offer https://example.org/a https://example.org/b https://example.org/c")
        self.report("The water pipe leaks near the library.")
        url="/api/cases/"+c1+"/verification"
        flagged=self.c.post(url,headers=self.headers,json={"previous":0,"state":"needs_verification","reason":"Clarify the attached references."}).json()["reviews"][-1]
        appealed=self.c.post(url,headers=self.owner,json={"previous":flagged["id"],"state":"appealed","reason":"The leak remains active."}).json()["reviews"][-1]
        self.assertEqual(self.c.post(url,headers=self.headers,json={"previous":appealed["id"],"state":"genuine","reason":"Field evidence confirms the broken pipe."}).status_code,200)
        self.assertEqual(self.c.get("/api/officer/verification",headers=self.headers).json()["matrix"]["FP"],1)
        today=date.today();q=f"{today.year}-Q{(today.month-1)//3+1}"
        groups=self.c.get("/api/officer/inspections",params={"quarter":q},headers=self.headers).json()["recurrence"]
        self.assertTrue(groups)
        obj={"quarter":q,"case_id":groups[0]["case_id"],"reason":"Check pipe condition across both sites."}
        iid=self.c.post("/api/officer/inspections",headers=self.headers,json=obj).json()["id"]
        self.assertEqual(self.c.post("/api/officer/inspections",headers=self.headers,json=obj).json()["id"],iid)
        self.assertEqual(self.c.post("/api/officer/inspections/"+iid,headers=self.headers,json={"revision":0,"findings":"Two damaged joints observed.","follow_up":"Recheck both repairs next quarter."}).status_code,200)
