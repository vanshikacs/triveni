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
import asyncio
from urllib.parse import parse_qs
from twilio.request_validator import RequestValidator
from unittest.mock import AsyncMock,patch
import httpx
from uuid import uuid4
from fastapi.testclient import TestClient
from server.main import app
from server.notifications import deliver

class MockWhatsApp:
    """Signed inbound requests, real outbox and a local-only provider transport."""
    def __init__(self, test):
        from server import twilio_wa as wa
        self.test, self.wa, self.seq, self.sent = test, wa, 0, []
        self.origin, self.token, self.account = "https://exercise.example", "fixture-token", "AC"+"a"*32
        self.status_code = 201
        test.enterContext(patch.object(wa,"drain",new_callable=AsyncMock))
        test.enterContext(patch.dict(os.environ,TWILIO_ACCOUNT_SID=self.account,TWILIO_AUTH_TOKEN=self.token,
            TWILIO_WHATSAPP_FROM="+12025550100",TRIVENI_CHANNEL_SECRET="s"*40,
            TRIVENI_WHATSAPP_MODE="sandbox",PUBLIC_BASE_URL=self.origin))

    def inbound(self,number,body):
        from server.cases import connection
        self.seq+=1
        sid="SM"+format(self.seq,"032x")
        fields=dict(From="whatsapp:"+number,To=self.wa.configured_sender(),AccountSid=self.account,Body=body,MessageSid=sid)
        path=self.wa.BASE+"/inbound"
        sig=RequestValidator(self.token).compute_signature(self.origin+path,fields)
        self.test.assertEqual(self.test.client.post(path,data=fields,headers={"X-Twilio-Signature":sig}).status_code,200)
        asyncio.run(self.wa.process_one(None))
        with connection() as db:
            row=db.execute("SELECT reply_cipher FROM wa_jobs WHERE dedup=?",(sid,)).fetchone()
            return self.wa.vault().decrypt(row[0]).decode()

    def send(self):
        def transport(req):
            self.sent.append(parse_qs(req.content.decode()))
            return httpx.Response(self.status_code,json={"sid":"SM"+uuid4().hex})
        async def run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
                for _ in range(100):
                    if not await self.wa.send_one(client):return
                raise AssertionError("Outbox did not drain")
        asyncio.run(run())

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

    def test_receipt_map_uses_only_owners_pin_and_matching_public_office(self):
        from server.observations import distance
        cid=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="The water pipe leaks near a park.",
                        location="Park gate GPS 26.85, 80.94",location_id=self.place))["id"]
        path="/cases/"+cid+"/map"
        directory=Path(os.environ["TRIVENI_RESOURCE_DIRECTORY"])
        office=dict(name="Water office",kind="water",department_id="TRV-water-urban",lat=26.86,lon=80.95,accuracy_m=20,
                    location_id=self.place,public_listing=True,source="https://example.invalid/test",verified_until=int(time.time())+3600)
        excluded=[dict(office,lat=26.85,lon=80.94,**change) for change in (
            {"public_listing":False},{"department_id":"TRV-water-rural"},{"location_id":"village-165576"},
            {"verified_until":1},{"department_id":None})]
        directory.write_text(json.dumps([*excluded,dict(office,name="Distant office",lat=27.0),office]))
        result=self.call("GET",path,self.owner)
        self.assertEqual(result["office"]["name"],office["name"])
        self.assertEqual(result["office"]["distance_m"],distance({"lat":26.85,"lon":80.94},office))
        self.assertEqual(set(result["office"]),{"name","kind","lat","lon","demonstration","distance_m"})
        self.call("GET",path,{},status=404)
        self.call("GET",path,{"X-Case-Token":"z"*48},status=404)
        directory.write_text(json.dumps(excluded))
        missing=self.call("GET",path,self.owner)
        self.assertIsNone(missing["office"])
        self.assertEqual(missing["department"],"TRV-water-urban")
        no_pin=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="The water pipe leaks by the school.",location_id=self.place))["id"]
        directory.write_text(json.dumps([office]))
        no_coords=self.call("GET","/cases/"+no_pin+"/map",self.owner)
        self.assertIsNone(no_coords["pin"]);self.assertIsNone(no_coords["office"])

    def test_status_transcript_privacy_latest_revision_and_failed_voice(self):
        cid=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="The water pipe leaks beside the bus stop.",location_id=self.place))["id"]
        path="/cases/"+cid
        self.call("POST",path+"/process",self.owner,{})
        old=self.call("GET",path+"/spoken-status",self.owner)
        self.assertIn(cid,old["text"])
        self.assertIn("शिकायत",self.call("GET",path+"/spoken-status?language=hi",self.owner)["text"])
        self.assertIn(self.client.get("/api"+path+"/spoken-status",headers=self.auth["police"]).status_code,(403,404))
        self.call("GET",path+"/spoken-status?language=unknown",self.owner,status=422)
        private=self.call("POST",path+"/communications",self.owner,dict(channel="private",note="Private citizen clarification"))
        self.call("GET",path+"/spoken-status?message_id="+str(private["id"]),self.owner,status=404)
        official=self.call("POST",path+"/communications",self.auth["water"],dict(channel="official",note="The inspection is underway."))
        new=self.call("GET",path+"/spoken-status",self.owner)
        self.assertNotEqual(old["transcript_hash"],new["transcript_hash"])
        self.assertIn("The inspection is underway.",new["text"])
        self.assertNotIn("Private citizen clarification",new["text"])
        self.call("POST",path+"/spoken-status",self.owner,dict(language="en",transcript_hash=old["transcript_hash"]),409)
        with patch.dict(os.environ,TRIVENI_TTS_API_KEY="test",TRIVENI_TTS_LANGUAGES="en, hi"), patch("server.channel_media.synthesize",new=AsyncMock(return_value=None)):
            self.assertEqual(self.call("GET",path+"/spoken-status",self.owner)["voice_source"],"provider")
            self.call("POST",path+"/spoken-status",self.owner,dict(language="en",message_id=official["id"]),503)
            regional=self.call("POST",path+"/communications",self.auth["water"],dict(channel="official",note="हमनी के गाँव में पानी नइखे आवत।"))
            reply=self.call("GET",path+"/spoken-status?message_id="+str(regional["id"]),self.owner)
            self.assertEqual((reply["language"],reply["voice_source"]),("bho",None))

    def test_shared_predicate_split_is_grounded_in_two_assets(self):
        from server.tickets import separate_faults
        parts=separate_faults("Hamare area mein streetlight aur road dono kharab hain.",self.place,"",False)
        self.assertEqual(set(parts),{"road","streetlight"})
        self.assertFalse(separate_faults("Hamare area mein streetlight aur road dono kharab nahi hain.",self.place,"",False))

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
            # The lifespan worker may already own this job when the manual drain finishes.
            deadline=time.monotonic()+5
            while item["state"]=="sending" and time.monotonic()<deadline:
                time.sleep(.02)
                item=next(n for n in self.call("GET","/officer/notifications",self.admin) if n["id"]==item["id"])
            self.assertEqual(item["state"],"smtp_accepted")
            msg=smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertEqual(msg["To"],"desk@test.example")
            attached=[p for call in smtp.return_value.__enter__.return_value.send_message.call_args_list for p in call.args[0].iter_attachments()]
            self.assertTrue(any(p.get_content_type()=="application/pdf" and p.get_payload(decode=True).startswith(b"%PDF") for p in attached))
            raw=json.dumps(dict(notification_id=item["id"],case_id=case["id"],outcome="delivered")).encode()
            stamp=str(int(time.time()))
            path="/api/officer/notifications/delivery-confirmation"
            headers={"Content-Type":"application/json","X-Delivery-Time":stamp}
            self.assertEqual(self.client.post(path,headers=headers,content=raw).status_code,403)
            headers["X-Delivery-Signature"]=hmac.new(secret.encode(),stamp.encode()+b"."+raw,hashlib.sha256).hexdigest()
            for _ in range(2):
                res=self.client.post(path,headers=headers,content=raw)
                self.assertEqual(res.json(),{"state":"provider_delivered"})

    def test_unified_map_counts_owned_pins_supporting_offices_and_date_filters(self):
        from datetime import datetime,timedelta,timezone
        from server.observations import distance
        peer={"X-Case-Token":secrets.token_hex(24)}
        def report(headers,location):
            return self.call("POST","/cases",headers,dict(request_id=str(uuid4()),text="The water pipe leaks at the blue park gate.",
                               location=location,location_id=self.place))
        one=report(self.owner,"Exercise park GPS 26.8431, 80.9473")
        two=report(peer,"Private address GPS 26.8437, 80.9479")
        cid=one["id"];work="/officer/cases/"+cid
        self.call("POST","/officer/cases/"+two["id"]+"/decision",self.admin,dict(category="water",department="TRV-water-urban",
                  urgency="P3",revision=self.call("GET","/cases/"+two["id"],peer)["revision"],
                  incident_id=one["incident_id"],reason="Confirmed the same water pipe and park gate."))
        resource=dict(kind="water",name="Demo water office",department_id="TRV-water-urban",public_listing=True,demonstration=True,
                      source="https://example.invalid/directory",verified_until=int(time.time())+3600,
                      location_id=self.place,lat=26.85,lon=80.94)
        hospital=dict(resource,kind="hospital",name="Demo hospital",department_id="TRV-health",lat=26.87)
        Path(os.environ["TRIVENI_RESOURCE_DIRECTORY"]).write_text(json.dumps([resource,hospital]))
        invitation=self.call("POST",work+"/assistance",self.auth["water"],dict(department="TRV-health",reason="Inspect the reported water contamination."))["id"]
        def mine(q=""):
            return self.call("POST","/geography?mine=true"+q,{},dict(receipts=[dict(case_id=cid,token=self.owner["X-Case-Token"])]))
        self.assertEqual(len(mine()["points"][0]["offices"]),1)
        self.call("POST","/officer/assistance/"+invitation,self.auth["medical"],dict(state="acknowledged",reason="Joined this incident."))
        self.call("POST","/cases/"+cid+"/communications",self.auth["water"],dict(channel="official",note="The crew inspected the valve."))
        self.call("POST","/cases/"+cid+"/communications",self.auth["water"],dict(channel="private",note="Private receipt reply."))
        data=mine();p=data["points"][0];hot=data["hotspots"][0]
        self.assertEqual(p["latest"]["note"],"The crew inspected the valve.")
        self.assertNotIn("Private receipt reply",json.dumps(data))
        self.assertEqual((hot["incident_count"],hot["complaint_count"],hot["active_count"]),(1,2,1))
        self.assertEqual(set(p["case_ids"]),{cid});self.assertNotIn("Private address",json.dumps(data))
        self.assertEqual([o["role"] for o in p["offices"]],["primary","supporting"])
        self.assertEqual([o["distance_m"] for o in p["offices"]],[distance(p["pin"],o) for o in [resource,hospital]])
        self.assertEqual(self.call("GET","/geography",self.auth["water"])["points"][0]["offices"],p["offices"])
        public=self.call("GET","/geography",{});self.assertEqual(public["points"],[]);self.assertEqual(len(public["resources"]),2)
        bad=self.call("POST","/geography",{},dict(receipts=[dict(case_id=cid,token=peer["X-Case-Token"])]))
        self.assertEqual(bad["points"],[])
        day=datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
        self.assertEqual(len(mine(f"&start={day}&end={day}")["points"]),1)
        self.assertEqual(mine(f"&end={day-timedelta(days=1)}")["points"],[])
        self.call("GET",f"/geography?start={day}&end={day-timedelta(days=1)}",{},status=422)
        self.assertEqual(mine("&category=fire")["hotspots"],[])
        self.assertEqual(mine("&district=Sitapur")["points"],[])

    def test_geography_followup_support_brief_and_notices(self):
        bodies=[("Water pipe leaks at the park beside the east gate.",26.8431),
                ("A streetlight is broken on the north lane.",26.8445),
                ("Garbage collection stopped outside the west library.",26.8471)]
        paths=[]
        for text,lat in bodies:
            req=dict(request_id=str(uuid4()),text=text,location=f"GPS {lat}, 80.9473",location_id=self.place)
            if not paths:
                draft=self.call("POST","/intake-preview",self.owner,req)
                self.assertEqual(draft["question"]["key"],"supply")
                req.update(request_id=str(uuid4()),answers=[{"key":"supply","value":"The household connection since morning."}],preferred_language="hi")
                nxt=self.call("POST","/intake-preview",self.owner,req)
                self.assertEqual(nxt["reported_duration"],"since morning")
            cid=self.call("POST","/cases",self.owner,req)["id"]
            self.call("POST","/cases/"+cid+"/process",self.owner,{})
            paths.append("/cases/"+cid)
        path=paths[0];work="/officer"+path
        def geo(params="",auth=None):return self.call("GET","/geography"+params,auth or {})
        public=geo()
        self.assertEqual([r["incident_count"] for r in public["points"]],[3],public)
        self.assertNotIn("TC-",json.dumps(public))
        self.assertNotIn("26.8431",json.dumps(public))
        self.assertEqual(geo("?category=water")["hotspots"],[])
        self.assertEqual(len(geo("?category=water",self.auth["water"])["points"]),1)
        self.assertEqual(geo("",self.auth["police"])["points"],[])
        self.assertEqual(self.call("GET",path+"/timeline",self.owner)["intake_answers"][0]["key"],"supply")
        foreign={"X-Case-Token":"0"*40}
        self.assertIn(self.client.get("/api"+path+"/notices",headers=foreign).status_code,(403,404))
        feed=self.call("GET",path+"/notices",self.owner)
        self.assertGreater(feed["unread"],0)
        self.call("POST",path+"/notices/read",self.owner,{"through":feed["items"][0]["id"]})
        self.assertEqual(self.call("GET",path+"/notices",self.owner)["unread"],0)
        brief=self.call("GET",work+"/briefs",self.auth["water"])[0]["version"]
        download="/api"+work+"/briefs/"+str(brief)
        pdf=self.client.get(download,headers=self.auth["water"])
        self.assertTrue(pdf.content.startswith(b"%PDF"));self.assertIn("application/pdf",pdf.headers["content-type"])
        self.assertIn(self.client.get(download,headers=foreign).status_code,(403,404))
        rid=self.call("POST",work+"/assistance",self.auth["water"],dict(required=True,department="TRV-health",reason="Check potential impact on safe drinking water."))["id"]
        def act(kind,status=200,**kw):
            rev=self.call("GET",path+"/timeline",self.owner)["work"]["revision"]
            return self.call("POST",work+"/action",self.auth["water"],dict(action=kind,revision=rev,note="Crew inspected the main pipe.",**kw),status)
        act("accept");act("progress")
        eid=self.call("POST",path+"/evidence",self.auth["water"],dict(caption="Site inspection and repair confirmed at the east gate."))["id"]
        act("resolve",409,evidence_id=eid)
        self.call("POST","/officer/assistance/"+rid,self.auth["medical"],dict(state="acknowledged",reason="Health desk inspected the supply."))
        self.call("POST","/officer/assistance/"+rid+"/finish",self.auth["medical"],dict(reason="Water quality review completed."))
        act("resolve",evidence_id=eid)
        self.assertFalse(geo("?category=water",self.auth["water"])["points"])
        self.assertEqual(geo("?lifecycle=history",self.auth["water"])["points"][0]["status"],"awaiting_feedback")
        self.call("POST",path+"/feedback",self.owner,dict(cycle=1,outcome="confirmed",rating=5,note="Water is restored."))
        self.assertEqual(geo()["points"],[])
        self.assertEqual(geo("?history=true")["points"][0]["active_count"],2)
        self.call("POST",path+"/feedback",self.owner,dict(cycle=1,outcome="disputed",rating=2,note="The repaired pipe leaks again."))
        self.assertEqual(geo()["points"][0]["active_count"],3)
        self.assertGreater(self.call("GET",work+"/briefs",self.admin)[0]["version"],brief)
        self.assertEqual(self.client.get(download,headers=self.admin).content,pdf.content)

    def test_twilio_whatsapp_confirmation_replay_optout_and_receipts(self):
        import asyncio
        from urllib.parse import parse_qs, urlsplit
        from server import twilio_wa as wa
        from server.cases import connection
        acct="AC"+"a"*32;token="fixture-key";sender="whatsapp:+12025550101";to="whatsapp:+12025550102"
        # This test drives the queue through its mock transport. Keep the lifespan worker from racing it.
        with patch.object(wa,"drain",new_callable=AsyncMock), patch.dict(os.environ,TWILIO_ACCOUNT_SID=acct,TWILIO_AUTH_TOKEN=token,TWILIO_WHATSAPP_FROM=to,TRIVENI_CHANNEL_SECRET="k"*40,
                        TRIVENI_WHATSAPP_MODE="sandbox", PUBLIC_BASE_URL="", TRIVENI_PUBLIC_ORIGIN="",
                        RAILWAY_ENVIRONMENT_ID="test-env", RAILWAY_PUBLIC_DOMAIN="exercise.example"):
            requests=[]
            def transport(req):
                requests.append(parse_qs(req.content.decode()))
                return httpx.Response(201,json={"sid":"SM"+format(len(requests),"032x")})
            async def drain():
                async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
                    for _ in range(20):
                        incoming=await wa.process_one(client);outgoing=await wa.send_one(client)
                        if not incoming and not outgoing:break
            def signed(path,data):
                raw="https://exercise.example"+path+"".join(k+data[k] for k in sorted(data))
                return self.client.post(path,data=data,headers={"X-Twilio-Signature":base64.b64encode(hmac.digest(token.encode(),raw.encode(),"sha1")).decode()})
            path=wa.BASE+"/inbound"
            def incoming(i,text):
                return {"AccountSid":acct,"From":sender,"To":to,"MessageSid":"SM"+format(i,"032x"),"Body":text}
            first=incoming(10,"The water pipe leaks outside the park.")
            self.assertEqual(self.client.post(path,data=first).status_code,403)
            for _ in range(2):self.assertEqual(signed(path,first).status_code,200)
            asyncio.run(drain());self.assertEqual(len(requests),1)
            self.assertIn("DETAIL",requests[-1]["Body"][0])
            for i,t in enumerate(["DETAIL The main pipe for three days.","UPDATES ON","YES","STATUS"],11):
                self.assertEqual(signed(path,incoming(i,t)).status_code,200);asyncio.run(drain())
            with connection() as db:
                r=db.execute("SELECT * FROM triage_cases").fetchall()
                self.assertEqual(len(r),1);self.assertIn("three days",r[0]["text"])
                cid=r[0]["id"]
            self.assertIn(cid,requests[-1]["Body"][0])
            url=urlsplit(requests[-1]["StatusCallback"][0]);callback=url.path+"?"+url.query
            self.assertEqual((url.scheme, url.netloc), ("https", "exercise.example"))
            fields=dict(AccountSid=acct,MessageSid="SM"+format(len(requests),"032x"),MessageStatus="delivered")
            self.assertEqual(signed(callback,fields).status_code,204)
            self.assertEqual(signed(callback,dict(fields,MessageStatus="queued")).status_code,204)
            with connection(True) as db:
                self.assertEqual(db.execute("SELECT state FROM wa_jobs ORDER BY id DESC LIMIT 1").fetchone()[0],"delivered")
                db.execute("UPDATE wa_subscriptions SET last_inbound=0")
                wa.queue_update(db,cid,"overdue_review","expired-window")
            n=len(requests);asyncio.run(drain());self.assertEqual(len(requests),n)
            with connection() as db:self.assertEqual(db.execute("SELECT state FROM wa_jobs WHERE dedup='expired-window'").fetchone()[0],"template_unavailable")
            self.assertEqual(signed(path,incoming(15,"STATUS "+cid)).status_code,200);asyncio.run(drain())
            self.assertIn(cid,requests[-1]["Body"][0])
            self.assertEqual(signed(path,incoming(16,"STATUS TC-"+"0"*32)).status_code,200);asyncio.run(drain())
            self.assertIn("unavailable",requests[-1]["Body"][0])
            self.assertEqual(signed(path,incoming(17,"STOP")).status_code,200);asyncio.run(drain())
            with connection() as db:self.assertEqual(db.execute("SELECT opted_in FROM wa_subscriptions").fetchone()[0],0)

    def test_whatsapp_receipt_pairing_and_preference(self):
        from server import twilio_wa as wa
        from server.cases import connection
        acct="AC"+"c"*32
        sender="whatsapp:+12025550103"
        with patch.object(wa,"drain",new_callable=AsyncMock),patch.dict(os.environ,TWILIO_ACCOUNT_SID=acct,TWILIO_AUTH_TOKEN="fixture",TWILIO_WHATSAPP_FROM="",TWILIO_WHATSAPP_NUMBER="+12025550104",TRIVENI_CHANNEL_SECRET="s"*40,TRIVENI_WHATSAPP_MODE="sandbox",PUBLIC_BASE_URL="https://exercise.example"):
            import asyncio
            from twilio.request_validator import RequestValidator
            def turn(seq,body):
                sid="SM"+format(seq,"032x")
                fields=dict(From=sender,To=wa.configured_sender(),AccountSid=acct,Body=body,MessageSid=sid)
                sig=RequestValidator("fixture").compute_signature("https://exercise.example"+wa.BASE+"/inbound",fields)
                self.assertEqual(self.client.post(wa.BASE+"/inbound",data=fields,headers={"X-Twilio-Signature":sig}).status_code,200)
                asyncio.run(wa.process_one(None))
                with connection() as db:
                    job=db.execute("SELECT reply_cipher FROM wa_jobs WHERE dedup=?",(sid,)).fetchone()
                    return wa.vault().decrypt(job[0]).decode()
            cid=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="Water leaking near a school.",location_id=self.place))["id"]
            route="/janvaani/twilio/cases/"+cid
            self.call("POST",route+"/link",{}, {},404)
            code=self.call("POST",route+"/link",self.owner,{})["code"]
            self.assertIn("verified",turn(1,"LINK "+code))
            self.assertIn("expired",turn(2,"LINK "+code))
            self.assertFalse(self.call("GET",route+"/preferences",self.owner)["enabled"])
            self.call("POST",route+"/preferences",self.owner,dict(enabled=True))
            self.assertIn(cid,turn(3,"STATUS "+cid))
            turn(4,"STOP")
            self.assertFalse(self.call("GET",route+"/preferences",self.owner)["enabled"])
            turn(5,"The water pipe has leaked for three days")
            turn(6,"At the main pipe by the fictional blue gate")
            reply=turn(7,"yes")
            web=turn(8,"WEB").split()[-1]
            ticket=self.call("POST","/janvaani/twilio/claim",{},dict(code=web))
            mobile_id="TC-"+ticket["request_id"].replace("-","")
            self.assertIn(mobile_id,reply)
            self.call("GET","/cases/"+mobile_id,{"X-Case-Token":ticket["token"]})
            self.call("GET","/cases/"+cid,{"X-Case-Token":ticket["token"]},status=404)
            self.call("POST","/janvaani/twilio/claim",{},dict(code=web),403)
            with connection() as db:
                self.assertTrue(db.execute("SELECT answers FROM intake_answers WHERE case_id=?",(mobile_id,)).fetchone())
                self.assertEqual(db.execute("SELECT original FROM wa_case_sources WHERE case_id=?",(mobile_id,)).fetchone()[0],"The water pipe has leaked for three days")

    def test_website_number_consent_expiry_and_channel_failure(self):
        from server.cases import connection,initialize
        wa=MockWhatsApp(self)
        create=dict(request_id=str(uuid4()),text="Fictional water leak beside the library entrance.",location_id=self.place)
        with patch.dict(os.environ,TRIVENI_WHATSAPP_MODE=""):
            cid=self.call("POST","/cases",self.owner,create)["id"]
            path="/janvaani/twilio/cases/"+cid
            self.call("POST",path+"/link",self.owner,{},503)
        form={"number":"98765 00001","consent":True}
        self.call("POST",path+"/link",self.owner,dict(form,consent=False),422)
        self.call("POST",path+"/link",self.owner,dict(form,number="invalid"),422)
        code=self.call("POST",path+"/link",self.owner,form)["code"]
        with connection(True) as db:db.execute("UPDATE wa_pairing SET expires=0")
        self.assertIn("expired",wa.inbound("+919876500001","LINK "+code))
        code=self.call("POST",path+"/link",self.owner,form)["code"]
        self.assertIn("expired",wa.inbound("+12025550103","LINK "+code))
        self.assertFalse(self.call("GET",path+"/preferences",self.owner)["linked"])
        self.assertIn("enabled",wa.inbound("+919876500001","LINK "+code))
        self.assertIn("expired",wa.inbound("+919876500001","LINK "+code))
        initialize()
        with patch.dict(os.environ,TRIVENI_WHATSAPP_MODE=""):
            prefs=self.call("GET",path+"/preferences",self.owner)
            self.assertTrue(prefs["enabled"])
            self.assertEqual(prefs["updates"][0]["state"],"channel_unavailable")
        wa.status_code=400
        wa.send()
        self.assertEqual(self.call("GET",path+"/preferences",self.owner)["updates"][0]["state"],"failed")
        self.call("POST",path+"/preferences",self.owner,dict(enabled=False))
        self.assertFalse(self.call("GET",path+"/preferences",self.owner)["enabled"])
        self.assertIn("enabled",wa.inbound("+919876500001","UPDATES ON "+cid))
        self.assertTrue(self.call("GET",path+"/preferences",self.owner)["enabled"])
        self.assertIn("unavailable",wa.inbound("+12025550103","UPDATES ON "+cid))
        wa.status_code=201
        case="/cases/"+cid
        assessed=self.call("POST",case+"/process",self.owner,{})
        self.call("POST","/officer"+case+"/decision",self.admin,
                  dict(revision=assessed["revision"],category="water",urgency="P3",department="TRV-water-urban",
                       location_id=self.place,reason="Inspection verified the municipal water asset."))
        revision=self.call("GET",case+"/timeline",self.owner)["work"]["revision"]
        result=self.call("POST","/officer"+case+"/action",self.admin,
                         dict(action="accept",revision=revision,assignee="Pipe crew",note="Crew acknowledged the water complaint."))
        proof=self.call("POST",case+"/evidence",self.admin,dict(caption="The repaired pipe held pressure during inspection."))["id"]
        self.call("POST","/officer"+case+"/action",self.admin,
                  dict(action="resolve",revision=result["revision"],evidence_id=proof,note="Repair submitted for confirmation."))
        wa.send()
        self.assertIn("rating",wa.inbound("+919876500001","YES, problem solved."))
        self.assertIn("recorded",wa.inbound("+919876500001","5"))
        self.assertEqual(self.call("GET",case+"/timeline",self.owner)["work"]["status"],"verified")
        self.assertIn("complaint_closed",[j["event"] for j in self.call("GET",path+"/preferences",self.owner)["updates"]])
        wa.inbound("+919876500001","NEW")
        wa.inbound("+919876500001","A streetlight is broken near the fictional library.")
        wa.inbound("+919876500001","YES")
        code=wa.inbound("+919876500001","WEB").split()[-1]
        ticket=self.call("POST","/janvaani/twilio/claim",{},dict(code=code))
        new_cid="TC-"+ticket["request_id"].replace("-","")
        new_path="/janvaani/twilio/cases/"+new_cid+"/preferences"
        self.assertFalse(self.call("GET",new_path,{"X-Case-Token":ticket["token"]})["enabled"])

    def test_outside_window_requires_approved_utility_and_one_receipt_variable(self):
        from server.wa_lifecycle import approved_template
        wa=MockWhatsApp(self)
        sid="HX"+"a"*32
        calls=[]
        approval={"status":"approved","category":"UTILITY","content_type":"twilio/text"}
        template={"sid":sid,"types":{"twilio/text":{"body":"Complaint {{1}} has a new update."}}}
        def transport(request):
            self.assertEqual(request.method,"GET")
            calls.append(request.url.path)
            body={"sid":sid,"account_sid":wa.account,"whatsapp":approval} if request.url.path.endswith("/ApprovalRequests") else template
            return httpx.Response(200,json=body)
        async def check():
            async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
                self.assertIsNone(await approved_template(client,"sandbox","overdue_repair"))
                self.assertEqual(calls,[])
                self.assertEqual(await approved_template(client,"production","overdue_repair"),sid)
                approval["status"]="pending"
                self.assertIsNone(await approved_template(client,"production","overdue_repair"))
                approval.update(status="approved",category="MARKETING")
                self.assertIsNone(await approved_template(client,"production","overdue_repair"))
                approval["category"]="UTILITY"
                template["types"]["twilio/text"]["body"]="Appointment {{1}} at {{2}}"
                self.assertIsNone(await approved_template(client,"production","overdue_repair"))
        with patch.dict(os.environ,TWILIO_WHATSAPP_REMINDER_TEMPLATE_SID=sid):
            asyncio.run(check())

    def test_shared_incident_reminders_progress_and_whatsapp_feedback(self):
        from server import demo
        from server.cases import connection
        from server.notifications import reminders
        wa=MockWhatsApp(self)
        with patch.dict(os.environ,TRIVENI_DEMO_MODE="1",TRIVENI_DEMO_SECRET=secrets.token_urlsafe(32),
                        TRIVENI_OFFICER_TOKEN=secrets.token_urlsafe(32)):
            asyncio.run(demo.seed())
            tickets=[demo.receipt_for(f"D-{i:03}") for i in range(1,6)]
        cases=["TC-"+t["request_id"].replace("-","") for t in tickets]
        owners=[{"X-Case-Token":t["token"]} for t in tickets]
        phones=[f"+1202555011{i}" for i in range(5)]
        for cid,owner,phone in zip(cases,owners,phones):
            path="/janvaani/twilio/cases/"+cid
            code=self.call("POST",path+"/link",owner,dict(number=phone,consent=True))["code"]
            self.assertIn("enabled",wa.inbound(phone,"LINK "+code))
        cid=cases[0];path="/cases/"+cid
        wa.send();wa.sent.clear()
        def act(action,**kwargs):
            rev=self.call("GET",path+"/timeline",owners[0])["work"]["revision"]
            return self.call("POST","/officer"+path+"/action",self.admin,
                             dict(action=action,revision=rev,note="Field team recorded the repair.",**kwargs))
        act("accept",assignee="Repair desk");act("progress")
        post=dict(channel="official",note="The inspected pipe joint needs a replacement seal.",request_id=str(uuid4()))
        self.call("POST",path+"/communications",self.admin,post)
        self.call("POST",path+"/communications",self.admin,post)
        self.call("POST",path+"/communications",self.admin,dict(channel="private",note="Private receipt message."))
        wa.send()
        progress=[f for f in wa.sent if post["note"] in f["Body"][0]]
        self.assertCountEqual([f["To"][0] for f in progress],["whatsapp:"+n for n in phones])
        self.assertFalse(any("Private receipt message." in f["Body"][0] for f in wa.sent))
        with connection(True) as db:
            db.execute("UPDATE triage_cases SET received=received-? WHERE id=?",(120*3600,cid))
        reminders();reminders()
        for member,owner in zip(cases,owners):
            notices=self.call("GET","/cases/"+member+"/notices",owner)["items"]
            self.assertEqual(sum(n["event"]=="overdue_repair" for n in notices),1)
            self.assertEqual(sum(n["event"]=="department_update" for n in notices),1)
        proof=self.call("POST",path+"/evidence",self.admin,dict(caption="The replacement seal passed the field pressure test."))["id"]
        act("resolve",evidence_id=proof);wa.send()
        self.assertIn("rating",wa.inbound(phones[0],"NO"))
        self.assertIn("recorded",wa.inbound(phones[0],"2 The joint still drips."))
        detail=self.call("GET",path+"/timeline",owners[0])
        self.assertEqual(detail["work"]["status"],"reopened")
        self.assertEqual((detail["feedback"][0]["rating"],detail["feedback"][0]["outcome"]),(2,"disputed"))
        self.assertFalse(self.call("GET","/cases/"+cases[1]+"/timeline",owners[1])["feedback"])
        self.call("GET","/janvaani/twilio/officer/cases/"+cid+"/deliveries",self.auth["police"],status=404)
        history=self.call("GET","/janvaani/twilio/officer/cases/"+cid+"/deliveries",self.admin)
        self.assertTrue(any(j["event"]=="feedback_requested" and j["state"]=="accepted" for j in history))
        self.assertTrue(any(j["event"]=="overdue_repair" and j["state"]=="superseded" for j in history))
        self.assertNotIn(phones[0],json.dumps(history))

    def test_summary_access_schedule_and_email_retry(self):
        from server.cases import connection
        from server.notifications import reminders
        cid=self.call("POST","/cases",self.owner,dict(request_id=str(uuid4()),text="Water leaking at the library gate.",location_id=self.place))["id"]
        path="/api/officer/cases/department-summary?department=TRV-water-urban&days=7"
        self.assertEqual(self.client.get(path,headers=self.auth["medical"]).status_code,403)
        self.assertTrue(self.client.get(path,headers=self.auth["water"]).content.startswith(b"%PDF"))
        with patch.dict(os.environ,TRIVENI_DEPARTMENT_SUMMARY_DAYS="1",TRIVENI_REMINDER_HOURS="3"):
            with connection(True) as db:db.execute("UPDATE triage_cases SET received=? WHERE id=?",(int(time.time()//86400)*86400-100,cid))
            reminders();reminders()
            with connection() as db:
                records=db.execute("SELECT n.id,s.snapshot FROM summary_notices s JOIN notification_outbox n ON n.id=s.notice_id").fetchall()
                self.assertEqual(len(records),1)
                nid,snapshot=records[0]
                self.assertEqual(json.loads(snapshot)["Assigned incidents"],1)
                self.assertNotIn(cid,snapshot)
            while deliver():pass
            self.call("POST",f"/officer/notifications/{nid}/retry",self.admin,{})
            with patch.dict(os.environ,TRIVENI_SMTP_HOST="smtp.example",TRIVENI_SMTP_FROM="test@sender.example",TRIVENI_SMTP_SANDBOX_TO="desk@test.example",TRIVENI_PUBLIC_ORIGIN="https://portal.example"),patch("server.notifications.smtplib.SMTP") as smtp:
                while deliver():pass
                msg=smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
                self.assertEqual(next(msg.iter_attachments()).get_filename(),"TRIVENI-department-summary.pdf")
            with connection() as db:self.assertEqual(db.execute("SELECT state FROM notification_outbox WHERE id=?",(nid,)).fetchone()[0],"smtp_accepted")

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
        self.assertIn("awaiting_email_configuration",[v["state"] for v in notices])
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
