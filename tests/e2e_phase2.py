"""Exercise the built site, real FastAPI routes and an isolated, disk-backed DB. Run from repo root."""
import os
from contextlib import closing
from pathlib import Path
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import time

import httpx
from playwright.sync_api import expect, sync_playwright
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def register_report(page):
    submit=page.locator("form[aria-label='Complaint form'] button[type=submit]")
    submit.click()
    expect(page.locator("#intake-assessment")).to_be_visible()
    submit.click()


def verify(url, db_path, officer, reviewer):
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        page=browser.new_page()
        page.set_default_timeout(7000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url+"/#report")
        assert page.get_by_role("link",name="Emergency / आपातकाल · Call 112").get_attribute("href")=="tel:112"
        page.locator("#complaint").fill("Smoke is coming from the transformer at the blue gate beside the clinic.")
        register_report(page)
        expect(page.get_by_text("Complaint received",exact=True)).to_be_visible()
        expect(page.get_by_text("Limited rules fallback",exact=False)).to_be_visible()
        expect(page.get_by_text("Possible immediate danger.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Retry analysis").click()
        expect(page.get_by_role("button",name="Retry analysis")).to_be_enabled()
        page.reload()
        expect(page.get_by_text("Complaint received",exact=True)).to_be_visible()
        page.goto(url+"/#command")
        page.get_by_label("Staff access token").fill(officer)
        page.get_by_role("button",name="Open queue").click()
        expect(page.get_by_text("Original recommendation",exact=False)).to_contain_text("fire")
        page.get_by_label("Category",exact=False).select_option("power")
        page.get_by_label("Verified area",exact=False).select_option("village-165655")
        page.get_by_label("Department",exact=False).last.select_option("TRV-power")
        page.get_by_label("Reason for decision").fill("Officer identified the transformer and verified the village.")
        page.get_by_role("button",name="Save reviewed decision").click()
        expect(page.get_by_label("Reason for decision")).to_have_value("")
        page.get_by_label("Department inbox",exact=False).select_option("TRV-power")
        expect(page.get_by_text("Original recommendation",exact=False)).to_contain_text("fire")
        page.get_by_role("button",name="Sign out").click()
        page.get_by_label("Staff access token").fill(reviewer)
        page.get_by_role("button",name="Open queue").click()
        page.get_by_role("button",name="Approve routing example",exact=False).click()
        page.get_by_text("Decision audit history",exact=False).click()
        expect(page.get_by_text("example_approved",exact=True)).to_be_visible()
        assert not errors,errors
        with closing(sqlite3.connect(db_path)) as db:
            assert db.execute("SELECT count(*) FROM triage_cases").fetchone()[0]==1
            assert db.execute("SELECT count(*) FROM triage_examples").fetchone()[0]==1
            assert db.execute("SELECT count(*) FROM triage_log WHERE action='analysis_failed'").fetchone()[0]==2
        browser.close()


def run_browser(check):
    with tempfile.TemporaryDirectory() as tmp:
        db_path=str(Path(tmp)/"workflow.sqlite3")
        officer,reviewer=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        os.environ.update(TRIVENI_SERVE_WEB="1",TRIVENI_DATA_DB=db_path,TRIVENI_OFFICER_TOKEN=officer,TRIVENI_REVIEWER_TOKEN=reviewer)
        for name in ("OPENAI_API_KEY","ANTHROPIC_API_KEY","TRIVENI_LLM_API_KEY","TRIVENI_STT_API_KEY","TRIVENI_TTS_API_KEY",
                     "TRIVENI_SMTP_HOST","TRIVENI_EMBEDDING_MODEL"):
            os.environ.pop(name,None)
        sock=socket.socket()
        sock.bind(("127.0.0.1",0))
        url=f"http://127.0.0.1:{sock.getsockname()[1]}"
        server=uvicorn.Server(uvicorn.Config("server.main:app",log_level="error"))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started: break
                time.sleep(.05)
            health=httpx.get(url+"/api/health").json()
            assert not health["llm_configured"]
            check(url, db_path, officer, reviewer)
        finally:
            server.should_exit=True
            thread.join(10)


if __name__=="__main__":
    run_browser(verify)
    print("PASS: emergency, receipt, retry, reload, correction, department inbox, approved example and audit.")
