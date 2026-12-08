"""Verify the consolidated navigation, receipt deep links, private media and profile consent."""
import io
import os
import wave
import sqlite3
from pathlib import Path
from contextlib import closing
from playwright.sync_api import expect, sync_playwright
from e2e_phase2 import register_report, run_browser

def check(url,db,officer,reviewer):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER"))
        page=browser.new_page(viewport={"width":1440,"height":900})
        desk=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        for p in (page,desk):
            p.set_default_timeout(10000)
            p.on("pageerror",lambda e:errors.append(str(e)))
        def visit_menu(p,expected):
            nav=p.locator(".sidebar nav[aria-label='Portal navigation']")
            expect(nav.locator("a")).to_have_text(list(expected))
            for label,route in expected.items():
                nav.get_by_role("link",name=label,exact=True).click()
                expect(p.locator("main")).to_have_attribute("data-route",route)
                expect(p.locator("main h1").first).to_be_visible()
        page.goto(url)
        visit_menu(page,{"Home":"home","Report an Issue":"report","My Complaints":"history","Incident Map":"locations","Chat / JanVaani":"messages","Jan Samman":"samman","My Profile":"profile","Help and Support":"help"})
        page.goto(url+"/#janvaani")
        expect(page.get_by_role("heading",name="Complaint conversations")).to_be_visible()
        expect(page.get_by_role("heading",name="Report and Track on WhatsApp")).to_be_visible()
        page.set_viewport_size({"width":390,"height":844})
        expect(page.get_by_role("heading",name="Complaint conversations")).to_be_hidden()
        page.get_by_role("navigation",name="Communication workspace").get_by_role("link",name="Chat",exact=True).click()
        expect(page.get_by_role("heading",name="Complaint conversations")).to_be_visible()
        expect(page.get_by_role("heading",name="Report by Telephone")).to_be_hidden()
        page.set_viewport_size({"width":1440,"height":900})
        page.goto(url+"/#help")
        page.get_by_label("Search help").fill("receipt")
        expect(page.get_by_text("Where can I track or reopen my complaint?")).to_be_visible()
        page.get_by_text("Report a technical problem",exact=True).click()
        page.get_by_label("What went wrong?").fill("Demonstration issue displaying the conversation list.")
        page.get_by_role("button",name="Send technical report").click()
        expect(page.locator("main")).to_contain_text("Technical report saved")
        page.goto(url+"/#profile")
        page.get_by_label("Account alias").fill("test_contributor")
        page.get_by_label("Passphrase",exact=False).fill("test-only-contributor-passphrase")
        page.get_by_label("Create a new account").check()
        page.get_by_role("button",name="Continue",exact=True).click()
        expect(page.get_by_text("Recovered receipts",exact=False)).to_be_visible()
        page.get_by_label("Chosen display name").fill("Fictional contributor")
        page.get_by_label("Preferred district").select_option(index=1)
        page.get_by_label("Publish my chosen name",exact=False).check()
        page.get_by_role("button",name="Save preferences").click()
        expect(page.get_by_text("Account preferences saved.")).to_be_visible()
        page.goto(url+"/#report")
        page.locator("#complaint").fill("The water pipe outside the exercise library is leaking.")
        page.locator("#lgd-location").select_option("municipal_corporation-249234")
        page.locator("#loc").fill("Exercise library GPS 26.85, 80.95")
        register_report(page)
        tracking=page.get_by_role("link",name="My complaints · Timeline and feedback")
        expect(tracking).to_be_visible()
        ref=tracking.get_attribute("href").split("/")[-1]
        tracking.click()
        expect(page.locator("main h2").first).to_contain_text(ref)
        page.locator("main").get_by_role("link",name="Incident Map",exact=True).click()
        expect(page).to_have_url(url+"/#locations/"+ref)
        expect(page.locator("main")).to_contain_text("26.85000, 80.95000")
        page.locator("main").get_by_role("link",name="Messages",exact=True).click()
        page.set_viewport_size({"width":390,"height":844})
        page.get_by_role("button",name="Private Complaint Conversation").click()
        page.get_by_text("Add a photo or audio reply",exact=True).click()
        audio=io.BytesIO()
        with wave.open(audio,"wb") as fh:
            fh.setparams((1,2,8000,80,"NONE","NONE"));fh.writeframes(bytes(160))
        page.get_by_label("Or upload an audio clip").set_input_files({"name":"reply.wav","mimeType":"audio/wav","buffer":audio.getvalue()})
        page.get_by_role("button",name="Attach recording").click()
        page.get_by_role("button",name="Post",exact=True).click()
        expect(page.locator(".thread")).to_contain_text("Message saved.")
        page.get_by_role("link",name="← Conversations").click()
        expect(page.locator(".mail-index")).to_be_visible()
        expect(page.locator(".mail-thread")).to_be_hidden()
        desk.goto(url+"/#overview")
        desk.get_by_label("Department or staff access token").fill(reviewer)
        expect(desk.get_by_role("button",name="Open demo staff dashboard")).to_have_count(0)
        desk.get_by_role("button",name="Open workspace").click()
        visit_menu(desk,{"Overview":"overview","Assigned Incidents":"priority","Response Orchestrator":"orchestrator","Incident Map":"map","Messages":"messages","Departments":"authorities","Performance and Analytics":"analytics","Reports and Audit":"reports"})
        desk.goto(url+"/#messages/"+ref)
        desk.get_by_role("button",name="Private Complaint Conversation",exact=False).click()
        desk.get_by_role("button",name="Play audio reply").click()
        expect(desk.locator(".thread audio")).to_be_visible()
        desk.get_by_role("button",name="Department Updates",exact=False).click()
        desk.get_by_label("Incident update").fill("The water desk reviewed the fictional library report.")
        desk.get_by_role("button",name="Post",exact=True).click()
        expect(desk.locator(".thread")).to_contain_text("Message saved.")
        page.goto(url+"/#messages/"+ref)
        expect(page.locator(".thread")).to_contain_text("reviewed the fictional library report")
        desk.goto(url+"/#desk/"+ref)
        desk.get_by_text("Department PDF and delivery history",exact=True).click()
        with desk.expect_download() as download:
            desk.get_by_role("button",name="Download PDF",exact=True).first.click()
        assert Path(download.value.path()).read_bytes().startswith(b"%PDF-")
        with desk.expect_popup() as preview:
            desk.get_by_role("button",name="View PDF",exact=True).first.click()
        preview.value.wait_for_url("blob:**")
        preview.value.close()
        with closing(sqlite3.connect(db)) as store:
            record=store.execute("SELECT json_extract(current,'$.suggested_department'),run_info FROM triage_cases WHERE id=?",(ref,)).fetchone()
            assert record[0]=="TRV-water-urban" and record[1]
            assert store.execute("SELECT count(*) FROM notice_briefs n JOIN notification_outbox o ON o.id=n.notice_id WHERE o.case_id=?",(ref,)).fetchone()[0]
        desk.goto(url+"/#reports")
        with desk.expect_download() as summary:
            desk.get_by_role("button",name="Download summary PDF",exact=True).click()
        assert Path(summary.value.path()).read_bytes().startswith(b"%PDF-")
        desk.goto(url+"/#health")
        expect(desk.locator("main")).to_contain_text("Technical problem reports")
        expect(desk.locator("main")).to_contain_text("TECH-")
        page.goto(url+"/#profile")
        expect(page.get_by_label("Chosen display name")).to_have_value("Fictional contributor")
        page.get_by_role("button",name="Link my receipts").click()
        expect(page.get_by_text("Receipts linked",exact=False)).to_be_visible()
        page.goto(url+"/#samman")
        expect(page.get_by_role("heading",name="Jan Samman",exact=True)).to_be_visible()
        expect(page.locator(".honour-kpis > div").nth(1)).to_contain_text("0")
        page.get_by_role("link",name="Citizen Leaderboard",exact=True).click()
        expect(page.locator("main")).to_contain_text("0 eligible participants")
        page.get_by_role("link",name="Department Leaderboard",exact=True).click()
        expect(page.get_by_text("No area meets the publication threshold",exact=False)).to_be_visible()
        assert not errors,errors
        browser.close()

if __name__=="__main__":
    run_browser(check)
    print("PASS: role navigation, support, consent, receipt map, mobile messages, private voice reply and ranking eligibility.")
