"""Exercise the production build in three independently authenticated contexts and restart its server."""
from contextlib import contextmanager,closing
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import expect,sync_playwright

@contextmanager
def server(root,port,*,reset=False):
    cmd=[sys.executable,"-m","scripts.community_demo","--workspace",str(root),"--port",str(port)]
    if reset:cmd.append("--reset")
    proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    url=f"http://127.0.0.1:{port}"
    try:
        for _ in range(150):
            if proc.poll() is not None:raise RuntimeError("Demo failed to start")
            try:
                with urlopen(url+"/api/ready",timeout=1) as r:
                    if r.status==200:break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("Readiness timed out")
        yield url
    finally:
        proc.terminate();proc.wait(15)

def enter(page,url,alias,password):
    page.goto(url+"/#profile")
    page.get_by_label("Account alias").fill(alias)
    page.get_by_label("Passphrase",exact=False).fill(password)
    page.get_by_role("button",name="Continue",exact=True).click()
    expect(page.get_by_text("Recovered receipts",exact=False)).to_be_visible()

def run():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        root=Path(tmp)
        with closing(socket.socket()) as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER"))
        a=browser.new_context(viewport={"width":390,"height":844})
        b=browser.new_context(viewport={"width":390,"height":844})
        staff=browser.new_context(viewport={"width":1440,"height":1000})
        phone=a.new_page();neighbor=b.new_page();desk=staff.new_page()
        # Timestamp actual rendered updates in each independent browser, even when the Python driver is busy on another page.
        probe="""arg=>{const watch=()=>{if(!window[arg[0]]&&document.body.innerText.includes(arg[1]))window[arg[0]]=Date.now()};watch();new MutationObserver(watch).observe(document.body,{subtree:true,childList:true,characterData:true});}"""
        with server(root,port) as url:
            creds=json.loads((root/"presenter-accounts.json").read_text())
            enter(phone,url,"citizen_a",creds["citizen_a"]);enter(neighbor,url,"citizen_b",creds["citizen_b"])
            neighbor.goto(url+"/#community");expect(neighbor.get_by_text("Subscribed locality",exact=False)).to_be_visible()
            desk.goto(url+"/#desk");desk.get_by_label("Department or staff access token").fill(creds["roads_officer"])
            desk.get_by_role("button",name="Open workspace").click()
            expect(desk.get_by_label("Incident search",exact=False).or_(desk.get_by_placeholder("Landmark, case or incident")).first).to_be_visible()
            desk.get_by_role("button",name="Notifications",exact=True).click()
            expect(desk.get_by_role("heading",name="Recent updates")).to_be_visible()
            desk.evaluate(probe,["sawCase","department recommended"])
            neighbor.evaluate(probe,["sawLocal","Help verify"])
            phone.goto(url+"/#report/photo")
            phone.locator("#complaint").fill("There is a large pothole in the road near the public bus stop.")
            phone.locator("#lgd-location").select_option("municipal_corporation-249234")
            sample=Path("data/jury-road-sample.jpg")
            phone.locator("input[type=file][accept='image/jpeg,image/png']").first.set_input_files(sample)
            phone.get_by_label("Invite local observations").check()
            phone.evaluate("""()=>{const send=XMLHttpRequest.prototype.send;XMLHttpRequest.prototype.send=function(body){
                const start=performance.now();this.upload.addEventListener('loadend',()=>{window.reportUploadMs=performance.now()-start},{once:true});
                return send.call(this,body);
            }}""")
            with phone.expect_response(lambda r:r.url.endswith("/cases/with-media") and r.request.method=="POST") as sent:
                phone.get_by_role("button",name="Submit photo report now").click()
            assert sent.value.ok,sent.value.status
            cid=sent.value.json()["id"];casepath="/api/cases/"+cid
            expect(neighbor.get_by_role("link",name="Road condition · Help verify")).to_be_visible()
            expect(desk.get_by_role("link",name="department recommended")).to_be_visible()
            staff_seen=desk.evaluate("window.sawCase");local_seen=neighbor.evaluate("window.sawLocal")
            desk.get_by_role("link",name="department recommended").click()
            expect(desk.get_by_text("Visual assessment requires officer review",exact=False)).to_be_visible()
            neighbor.get_by_role("link",name="Road condition · Help verify").click()
            expect(neighbor.get_by_text("No photograph cleared for sharing")).to_be_visible()
            neighbor.get_by_label("I have also observed this issue").check()
            neighbor.get_by_label("Comment for the officer").fill("I saw the same pothole yesterday.")
            neighbor.get_by_label("Additional photograph").set_input_files(sample)
            desk.evaluate(probe,["sawObservation","I saw the same pothole yesterday."])
            neighbor.get_by_role("button",name="Save observation").click()
            expect(desk.get_by_text("I saw the same pothole yesterday.",exact=True)).to_be_visible()
            desk.get_by_role("button",name="View contributed photograph").click()
            expect(desk.get_by_alt_text("Private community evidence")).to_be_visible()
            phone.get_by_role("link",name="My complaints · Timeline and feedback").click()
            phone.evaluate(probe,["sawDecision","Individual case status · acknowledged"])
            b.set_offline(True)
            desk.get_by_label("Incident action").select_option("accept")
            desk.get_by_label("Action note").fill("Roads desk accepted the report for field inspection.")
            desk.get_by_role("button",name="Save incident action").click()
            expect(phone.get_by_text("Roads desk accepted the report for field inspection.",exact=True)).to_be_visible(timeout=20000)
            phone.get_by_role("button",name="Notifications",exact=True).click()
            expect(phone.get_by_role("link",name="assignment accepted")).to_be_visible()
            reconnect=time.monotonic()
            b.set_offline(False)
            expect(neighbor.get_by_text("Accepted for processing",exact=True)).to_be_visible(timeout=20000)
            catchup=round((time.monotonic()-reconnect)*1000)
            assert neighbor.request.get(url+casepath).status==404
            with closing(sqlite3.connect(root/"community.sqlite3")) as db:
                stamps=dict(db.execute("SELECT action,min(at)*1000 FROM triage_log WHERE case_id=? GROUP BY action",(cid,)))
                assert db.execute("SELECT original FROM intake_photos WHERE case_id=?",(cid,)).fetchone()[0]==sample.read_bytes()
                assert db.execute("SELECT count(*) FROM triage_cases").fetchone()[0]==1
                assert db.execute("SELECT alias FROM citizen_wallet WHERE case_id=?",(cid,)).fetchone()[0]=="citizen_a"
                assert db.execute("SELECT alias,state FROM local_contributions").fetchone()==("citizen_b","pending")
                assert db.execute("SELECT count(*) FROM local_notices WHERE alias='citizen_b' AND action='assignment_accepted'").fetchone()[0]==1
            timing=phone.evaluate("performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/cases/with-media')).at(-1)?.duration")
            def delay(ts,action):return round(ts-stamps[action]) if ts else None
            metrics={"registration_http_ms":round(timing) if timing else None,"citizen_to_staff_ms":delay(staff_seen,"received"),
                "browser_upload_ms":phone.evaluate("Math.round(window.reportUploadMs)"),"reconnect_to_visible_update_ms":catchup,
                "citizen_to_community_ms":delay(local_seen,"received"),"community_to_officer_ms":delay(desk.evaluate("window.sawObservation"),"community_contribution_created"),
                "officer_to_citizen_ms":delay(phone.evaluate("window.sawDecision"),"assignment_accepted"),
                "fallback_analysis_ms":round(stamps["analysis_failed"]-stamps["received"])}
            for page in (phone,neighbor,desk):page.reload()
            expect(neighbor.get_by_text("Accepted for processing",exact=True)).to_be_visible()
            expect(desk.get_by_text("I saw the same pothole yesterday.",exact=True)).to_be_visible()
        with server(root,port):
            for page in (phone,neighbor,desk):page.reload()
            expect(phone.get_by_text("Roads desk accepted the report for field inspection.",exact=True)).to_be_visible()
            expect(neighbor.get_by_text("Accepted for processing",exact=True)).to_be_visible()
            expect(desk.get_by_text("I saw the same pothole yesterday.",exact=True)).to_be_visible()
        browser.close()
        with server(root,port,reset=True):
            with closing(sqlite3.connect(root/"community.sqlite3")) as db:
                assert db.execute("SELECT count(*) FROM triage_cases").fetchone()[0]==0
                assert db.execute("SELECT count(*) FROM local_notices").fetchone()[0]==0
                assert db.execute("SELECT count(*) FROM citizen_sessions").fetchone()[0]==0
                assert db.execute("SELECT count(*) FROM local_preferences WHERE enabled=1").fetchone()[0]==2
        print(json.dumps(metrics,indent=2))
        print("PASS three independent sessions, foreground notices, offline catch-up, private photo and persistence across a process restart.")

if __name__=="__main__":run()
