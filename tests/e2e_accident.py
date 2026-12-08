"""A mobile eyewitness and a separate authorized desk use the compiled app and disposable SQLite."""
import os
from playwright.sync_api import expect,sync_playwright
from e2e_phase2 import run_browser

def check(url,db,officer,reviewer):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER"))
        citizen=browser.new_page(viewport={"width":390,"height":844})
        desk=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        for page in (citizen,desk):
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.set_default_timeout(9000)
        desk.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
        citizen.goto(url+"/#report")
        citizen.locator("#complaint").fill("Road accident. Two passengers are injured at the fictional market.")
        citizen.locator("#lgd-location").select_option("municipal_corporation-249234")
        citizen.locator("#loc").fill("Exercise market GPS 26.85, 80.95 (reported accuracy ±8 m)")
        citizen.get_by_role("button",name="शिकायत भेजें").click()
        expect(citizen.get_by_text("Possible immediate danger.",exact=False)).to_be_visible()
        expect(citizen.get_by_role("heading",name="Incident assessment")).to_be_visible()
        desk.goto(url+"/#map")
        desk.get_by_label("Department or staff access token").fill(officer)
        desk.get_by_role("button",name="Open workspace").click()
        desk.get_by_role("button",name="Load OpenStreetMap").click()
        expect(desk.locator(".vera-marker")).to_have_count(1)
        desk.goto(url+"/#messages")
        desk.locator(".mail-index a").first.click()
        desk.get_by_label("Incident update",exact=True).fill("Exercise desk verified the reported crossing.")
        desk.get_by_role("button",name="Post",exact=True).click()
        expect(desk.get_by_text("Exercise desk verified the reported crossing.",exact=True)).to_be_visible()
        citizen.goto(url+"/#messages")
        citizen.locator(".mail-index a").first.click()
        expect(citizen.get_by_text("Exercise desk verified the reported crossing.",exact=True)).to_be_visible()
        citizen.get_by_role("button",name="Private Complaint Conversation",exact=False).click()
        citizen.get_by_label("Incident update",exact=True).fill("My private follow-up describes the crossing.")
        citizen.get_by_role("button",name="Post",exact=True).click()
        expect(citizen.get_by_text("My private follow-up describes the crossing.",exact=True)).to_be_visible()
        desk.goto(url+"/#desk")
        def action(name,note):
            desk.get_by_label("Incident action").select_option(name)
            desk.get_by_label("Action note").fill(note)
            with desk.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/action")) as saved:
                desk.get_by_role("button",name="Save incident action").click()
            assert saved.value.ok
            expect(desk.get_by_label("Action note")).to_have_value("")
        action("accept","Exercise desk acknowledges the accident.")
        action("progress","Exercise desk inspected the scene.")
        desk.get_by_label("Incident action").select_option("resolve")
        desk.get_by_label("Evidence description").fill("Fictional inspection recorded clearance and the completed repair.")
        desk.get_by_role("button",name="Save evidence").click()
        expect(desk.get_by_label("Completion evidence")).not_to_have_value("")
        action("resolve","Exercise clearance submitted for owner confirmation.")
        citizen.goto(url+"/#history")
        citizen.get_by_label("Resolution feedback").fill("I confirmed the reported outcome remotely.")
        citizen.get_by_role("button",name="Submit feedback").click()
        expect(citizen.get_by_text("feedback confirmed",exact=True)).to_be_visible()
        desk.goto(url+"/#map")
        expect(desk.get_by_text("No incidents in this selection.",exact=True)).to_be_visible()
        desk.goto(url+"/#reports")
        expect(desk.locator("tbody tr")).to_have_count(1)
        expect(desk.locator("tbody")).to_contain_text("Verified",ignore_case=True)
        assert not errors,errors
        browser.close()

if __name__=="__main__":
    run_browser(check)
    print("PASS: separate mobile citizen and officer sessions, accident assessment, map, official/private messages, evidence, verified closure and resolved history.")
