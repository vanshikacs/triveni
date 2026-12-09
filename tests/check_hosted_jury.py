"""Exercise the production mount twice with disposable databases and no delivery credentials."""
import argparse
from contextlib import closing,contextmanager
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
from threading import Thread
import time
from unittest.mock import patch
from uuid import uuid4

import httpx
import uvicorn

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

@contextmanager
def serve(app):
    config=uvicorn.Config(app,host="127.0.0.1",port=0,access_log=False)
    server=uvicorn.Server(config)
    with config.bind_socket() as sock:
        url=f"http://127.0.0.1:{sock.getsockname()[1]}"
        thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            deadline=time.monotonic()+30
            while not server.started:
                if not thread.is_alive() or time.monotonic()>deadline:raise RuntimeError("Service failed to start")
                time.sleep(.1)
            yield url
        finally:
            server.should_exit=True
            thread.join(25)
            assert not thread.is_alive()

def check(browser=False):
    token=secrets.token_urlsafe(36)
    environment={k:v for k,v in os.environ.items() if k.upper() in {
        "PATH","SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL","VIRTUAL_ENV","LOCALAPPDATA",
        "USERPROFILE","PROGRAMFILES","PROGRAMFILES(X86)","TRIVENI_TEST_BROWSER","COMSPEC","PATHEXT"}}
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"operational.sqlite3"
        environment.update(TRIVENI_DATA_DB=str(path),TRIVENI_SERVE_WEB="1",TRIVENI_JURY_ACCESS_TOKEN=token)
        with patch.dict(os.environ,environment,clear=True):
            from server.main import app
            from server.jury_host import workspace_path
            case=None
            for run in range(2):
                with serve(app) as url,httpx.Client(base_url=url,timeout=35,trust_env=False) as client:
                    api="/jury-workspace/api/"
                    assert client.get("/api/health").json()["fictional_workspace"] is False
                    assert client.get("/jury-workspace/").status_code==401
                    assert client.post(api+"showcase/enter/supervisor",json={}).status_code==401
                    login=client.get("/jury-workspace/",auth=("jury",token))
                    login.raise_for_status()
                    assert "HttpOnly" in login.headers["set-cookie"] and "Path=/jury-workspace/" in login.headers["set-cookie"]
                    deadline=time.monotonic()+180
                    while True:
                        health=client.get(api+"health")
                        if health.status_code==200:break
                        assert health.status_code==503 and time.monotonic()<deadline
                        time.sleep(.5)
                    assert health.json()["fictional_workspace"] and not health.json()["llm_configured"]
                    assert client.get(api+"janvaani/twilio/status").json()["mode"]=="unconfigured"
                    assert client.post(api+"showcase/enter/supervisor",json={},headers={"Origin":"https://unrelated.invalid"}).status_code==403
                    scenes=client.post(api+"showcase/enter/citizen",json={}).json()["featured"]
                    water=next(s for s in scenes if s["slug"]=="water")
                    cid="TC-"+water["request_id"].replace("-","")
                    receipt={"X-Case-Token":water["token"]}
                    desk={"Authorization":"Bearer "+client.post(api+"showcase/enter/case-water",json={}).json()["token"]}
                    details=client.get(api+"cases/"+cid+"/timeline",headers=receipt).json()
                    assert len(scenes)==5 and details["credibility"]["independent_receipts"]==12
                    assert client.get("/api/cases/"+cid+"/timeline",headers=receipt).status_code in (403,404)
                    assert client.get("/api/officer/incidents",headers=desk).status_code==403
                    assert client.post("/api/showcase/enter/supervisor",json={}).status_code in (404,405)
                    if run==0:
                        owner={"X-Case-Token":secrets.token_urlsafe(32)}
                        case=client.post("/api/cases",headers=owner,json={"request_id":str(uuid4()),
                            "text":"Water pipe leak at the test gate.","location_id":"municipal_corporation-249234"}).json()["id"]
                        action=client.post(api+"officer/cases/"+cid+"/action",headers=desk,json={
                            "action":"progress","note":"The replacement joint has arrived for inspection.","revision":details["work"]["revision"]})
                        action.raise_for_status()
                    assert client.get(api+"cases/"+case+"/timeline",headers=owner).status_code in (403,404)
                    assert client.get("/api/cases/"+case+"/timeline",headers=owner).status_code==200
                    after=client.get(api+"cases/"+cid+"/timeline",headers=receipt).json()
                    assert any("joint has arrived" in event["note"] for event in after["timeline"])
                    versions=client.get(api+"officer/cases/"+cid+"/briefs",headers=desk).json()
                    pdf=client.get(api+f"officer/cases/{cid}/briefs/{versions[0]['version']}",headers=desk)
                    assert pdf.content.startswith(b"%PDF-")
                    if run==0 and browser:
                        check_browser(url,token)
            with closing(sqlite3.connect(path)) as real,closing(sqlite3.connect(workspace_path()/"recording.sqlite3")) as fictional:
                assert real.execute("SELECT count(*) FROM triage_cases").fetchone()[0]==1
                assert fictional.execute("SELECT count(*) FROM demo_showcase").fetchone()[0]==5
    print("PASS: presenter gate, two databases, receipt and desk isolation, shared progress, protected PDF and restart persistence.")

def check_browser(url,token):
    from playwright.sync_api import sync_playwright,expect
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER","msedge"))
        context=browser.new_context(http_credentials={"username":"jury","password":token})
        page=context.new_page()
        page.goto(url+"/")
        page.evaluate("sessionStorage.setItem('triveni-case-wallet-v1','[]')")
        page.get_by_role("link",name="Jury workspace").click()
        panel=page.get_by_role("region",name="Jury cases")
        expect(panel.get_by_role("listitem")).to_have_count(5)
        panel.get_by_role("button",name="Staff case").first.click()
        expect(page.get_by_role("button",name="Save incident action")).to_be_visible()
        panel.get_by_role("button",name="Citizen receipt").click()
        expect(page.get_by_role("heading",name="Citizen-reported")).to_be_visible()
        assert page.evaluate("sessionStorage.getItem('triveni-case-wallet-v1')")== "[]"
        browser.close()
    print("PASS: browser navigated from the public portal to both hosted dashboards without changing the ordinary wallet.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",action="store_true")
    check(parser.parse_args().browser)
