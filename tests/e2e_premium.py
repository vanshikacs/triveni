"""Exercise multilingual draft review and the Bhojpuri repair tour through the built UI."""
import os
import sqlite3
from contextlib import closing
from playwright.sync_api import expect, sync_playwright
from e2e_phase2 import run_browser

def verify(url, db_path, officer, reviewer):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        page=browser.new_page(viewport={"width":390,"height":844})
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(url+"/#report")
        page.get_by_text("Try in your language",exact=False).first.click()
        for language in ("अवधी","भोजपुरी","हिन्दी","Hinglish","English"):
            with page.expect_response(lambda r:r.url.endswith("/api/intake-preview")) as response:
                page.locator(".intake-languages").get_by_role("button",name=language,exact=True).click()
            decision=response.value.json()["decision"]
            assert decision["suggested_department"]=="TRV-water-rural",decision
            expect(page.locator("#intake-assessment")).to_contain_text("water")
            expect(page.locator("form button[type=submit]")).to_be_disabled()
        with closing(sqlite3.connect(db_path)) as db:
            assert db.execute("SELECT count(*) FROM triage_cases").fetchone()[0]==0
        page.get_by_role("button",name="Start my own report").click()
        expect(page.locator("#complaint")).to_have_value("")
        page.set_viewport_size({"width":1280,"height":800})
        page.goto(url+"/#jury")
        page.get_by_role("button",name="Bhojpuri report to verified repair").click()
        actions=["Review and register the Bhojpuri report","Acknowledge and clarify in Messages","Record the field update",
                 "Submit field proof","Confirm the repair","Review the contribution and inspect recurrence"]
        for step,action in enumerate(actions,1):
            with page.expect_response(lambda r:r.url.endswith("/api/jury/advance"),timeout=30000) as response:
                page.get_by_role("button",name=action).click()
            assert response.value.ok,(action,response.value.text())
            state=response.value.json()
            assert state["step"]==step
        assert state["status"]=="verified" and state["quality"]==93.8,state
        assert state["reviewed"]==1 and state["recurring"]==1 and state["peer_groups"]==0
        assert state["recognition"]["points"]>0
        assert any("Which tap lost supply?" in note for note in state["correspondence"])
        assert any("blue gate has stopped running" in note for note in state["correspondence"])
        assert any("started repairs" in note for note in state["correspondence"])
        expect(page.get_by_role("heading",name="Drishti · exercise outcomes")).to_be_visible()
        page.reload()
        expect(page.get_by_text("Quarterly inspection candidates",exact=False)).to_contain_text("1")
        assert not errors,errors
        browser.close()

if __name__=="__main__":
    run_browser(verify)
    print("PASS: five real language previews, no sample registration, Bhojpuri repair, private messages, contribution, minimum sample and quarterly inspection.")
