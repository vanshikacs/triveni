"""Three browsers use the protected mounted service. Actual field-device acceptance is separate."""
import base64
from contextlib import contextmanager, closing, ExitStack
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import time
from unittest.mock import patch

import httpx
from playwright.sync_api import sync_playwright,expect
from e2e_community import enter
from check_hosted_jury import serve


@contextmanager
def service(root,gate,pin):
    env={k:v for k,v in os.environ.items() if not k.startswith(("TRIVENI_","RAILWAY_","OPENAI_","ANTHROPIC_","TWILIO_","AGORA_"))}
    dbfile=root/"operational.sqlite3"
    env.update(TRIVENI_DATA_DB=str(dbfile),TRIVENI_SERVE_WEB="1",TRIVENI_PRESENTATION_ENABLED="1",
               TRIVENI_PRESENTATION_ACCESS_TOKEN=gate,TRIVENI_PRESENTATION_PIN=pin)
    with patch.dict(os.environ,env,clear=True),ExitStack() as services:
        from server.main import app
        origin=services.enter_context(serve(app))
        with httpx.Client(base_url=origin,timeout=4) as c:
            for _ in range(150):
                try:
                    r=c.get("/presentation/",auth=("presenter",gate))
                    if r.cookies.get("triveni_presenter_access") and c.get("/presentation/api/ready").is_success:break
                except httpx.TransportError:pass
                time.sleep(.15)
            else:raise RuntimeError("Protected tenant did not become ready.")
        yield origin


def run():
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        root=Path(tmp)
        gate=secrets.token_urlsafe(36)
        pin=os.getenv("TRIVENI_TEST_PRESENTATION_PIN") or str(10000+secrets.randbelow(90000))
        auth="Basic "+base64.b64encode(("presenter:"+gate).encode()).decode()
        tenant=root/"operational.sqlite3.up-rise"
        real_push=os.getenv("TRIVENI_TEST_REAL_PUSH")=="1"
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER","msedge"))
        with service(root,gate,pin) as origin:
            url=origin+"/presentation"
            pages=[]
            for size in (390,412,1440):
                viewport={"width":size,"height":900}
                ctx=(pw.chromium.launch_persistent_context(root/str(size),channel="chrome",viewport=viewport,permissions=["notifications"],
                     ignore_default_args=["--disable-background-networking"]) if real_push and size!=1440 else browser.new_context(viewport=viewport))
                assert ctx.request.get(url+"/api/health").status==401
                assert ctx.request.get(url+"/",headers={"Authorization":auth}).ok
                pages.append(ctx.new_page())
            phone,neighbor,laptop=pages
            creds=json.loads((tenant/"presenter-accounts.json").read_text(encoding="utf8"))
            enter(phone,url,"citizen_a",creds["citizen_a"])
            enter(neighbor,url,"citizen_b",creds["citizen_b"])
            neighbor.goto(url+"/#community")
            expect(neighbor.locator("small").filter(has_text="Subscribed locality")).to_be_visible()
            if real_push:
                phone.goto(url+"/#community")
                for page in (phone,neighbor):
                    page.get_by_role("button",name="Enable device notifications").click()
                    expect(page.get_by_role("button",name="Disable device notifications")).to_be_visible(timeout=60000)
            phone.goto(url+"/#report/photo")
            phone.locator("#complaint").fill("Release exercise. There is a pothole in the road near the bus stop.")
            phone.locator("#lgd-location").select_option("municipal_corporation-249234")
            sample=Path("data/jury-road-sample.jpg")
            phone.locator("input[type=file][accept='image/jpeg,image/png']").first.set_input_files(sample)
            phone.get_by_label("Invite local observations").check()
            start=time.monotonic()
            with phone.expect_response(lambda r:r.url.endswith("/presentation/api/cases/with-media") and r.request.method=="POST") as saved:
                phone.get_by_role("button",name="Submit photo report now").click()
            assert saved.value.ok
            cid=saved.value.json()["id"]
            registration=round((time.monotonic()-start)*1000)
            expect(neighbor.get_by_role("link",name="Road condition · Help verify")).to_be_visible()
            neighbor.get_by_role("link",name="Road condition · Help verify").click()
            if real_push:wait_notification(neighbor,neighbor.url.split("#",1)[1])
            neighbor.get_by_label("I can provide additional information").check()
            neighbor.get_by_label("Comment for the officer").fill("Review the road edge in this exercise photograph.")
            neighbor.get_by_role("button",name="Save observation").click()
            expect(neighbor.get_by_text("Your observation was saved",exact=False)).to_be_visible()
            login_requests=[]
            laptop.on("request",lambda req: login_requests.append(req.url) if req.method=="POST" and req.url.endswith("/staff/login") else None)
            laptop.goto(origin+"/#overview")
            expect(laptop.get_by_role("link",name="Open protected officer PIN sign-in")).to_have_attribute("href","/presentation/#desk")
            laptop.get_by_label("Demo officer PIN or staff token").fill(pin)
            laptop.get_by_role("button",name="Open workspace").click()
            laptop.wait_for_url(url+"/#desk")
            assert login_requests==[url+"/api/staff/login"]
            assert laptop.evaluate("sessionStorage.getItem('triveni-staff-session')") is None
            expect(laptop.get_by_label("Incident search",exact=False).or_(laptop.get_by_placeholder("Landmark, case or incident")).first).to_be_visible()
            laptop.get_by_role("button",name="Notifications",exact=True).click()
            laptop.locator('dialog a[href="#desk/'+cid+'"]').filter(has_text="department recommended").first.click()
            expect(laptop.get_by_text("Review the road edge in this exercise photograph.",exact=True)).to_be_visible()
            token=laptop.evaluate("JSON.parse(sessionStorage.getItem('triveni-presentation:triveni-staff-session')).token")
            headers={"Authorization":"Bearer "+token}
            assert laptop.request.get(url+"/api/officer/cases/"+cid+"/local/original",headers=headers).body()==sample.read_bytes()
            assert laptop.request.get(url+"/api/state/database",headers=headers).status==403
            assert laptop.request.get(origin+"/api/officer/session",headers=headers).status==403
            assert laptop.request.post(origin+"/api/staff/login",headers={"Authorization":"Bearer "+pin},data={}).status==403
            phone.get_by_role("link",name="My complaints · Timeline and feedback").click()
            laptop.get_by_label("Incident action").select_option("accept")
            laptop.get_by_label("Action note").fill("Roads desk accepted the protected presentation complaint.")
            laptop.get_by_role("button",name="Save incident action").click()
            expect(phone.get_by_text("Roads desk accepted the protected presentation complaint.",exact=True)).to_be_visible(timeout=22000)
            if real_push:wait_notification(phone,"history/"+cid)
            expect(neighbor.get_by_text("Accepted for processing",exact=True)).to_be_visible(timeout=22000)
            for page in pages:page.reload()
            expect(phone.get_by_text("Roads desk accepted the protected presentation complaint.",exact=True)).to_be_visible()
            expect(laptop.get_by_text("Review the road edge in this exercise photograph.",exact=True)).to_be_visible()
            expect(neighbor.get_by_text("Accepted for processing",exact=True)).to_be_visible()
            for ctx,target,alias,link,heading in (
                (phone.context,"history/"+cid,"citizen_a","Sign in to recover this receipt","Case timeline"),
                (neighbor.context,neighbor.url.split("#",1)[1],"citizen_b","Sign in to view your locality","Your observation")):
                fresh=ctx.new_page()
                fresh.goto(url+"/#"+target)
                fresh.get_by_role("link",name=link).click()
                fresh.get_by_label("Account alias").fill(alias)
                fresh.get_by_label("Passphrase",exact=False).fill(creds[alias])
                fresh.get_by_role("button",name="Continue",exact=True).click()
                fresh.wait_for_url("**/#"+target)
                expect(fresh.get_by_role("heading",name=heading,exact=True)).to_be_visible()
                fresh.close()
        with service(root,gate,pin) as origin:
            admin={"Authorization":"Bearer "+creds["administrator"]}
            trace=laptop.request.get(origin+"/presentation/api/state/database/receipt",params={"case_id":cid},headers=admin)
            assert trace.ok
            proof=trace.json()
            assert proof["intake_photo"]["bytes"]==sample.stat().st_size and proof["community"][0]["kind"]=="information"
            assert {"community_contribution_created","assignment_accepted"}<={e["action"] for e in proof["history"]}
            with closing(sqlite3.connect(root/"operational.sqlite3")) as db:
                assert db.execute("SELECT count(*) FROM triage_cases").fetchone()[0]==0
        browser.close()
        if real_push:
            phone.context.close()
            neighbor.context.close()
        metrics={"local_browser_profiles":3,"presentation_case":cid,"submit_to_receipt_ms":registration,"cold_links_recovered":2,
                 "survived_restart":True,"operational_case_count":0,"real_desktop_push":real_push,"physical_devices":0}
        print(json.dumps(metrics))
        if os.getenv("TRIVENI_TEST_EVIDENCE"):
            Path(os.environ["TRIVENI_TEST_EVIDENCE"]).write_text(json.dumps({"scope":"Isolated automated presentation rehearsal",
                "measurements":metrics,"redacted_receipt":proof},indent=2)+"\n",encoding="utf8")

def wait_notification(page,route):
    page.wait_for_function("""async route=>{
        const reg=await navigator.serviceWorker.getRegistration();
        return reg?.scope===new URL('./',location.href).href && (await reg.getNotifications()).some(n=>n.data?.route===route);
    }""",arg=route,timeout=65000)


if __name__=="__main__":run()
