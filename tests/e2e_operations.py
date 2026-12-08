"""Citizen → department repair → feedback → reviewer recognition in the built browser application."""
import os
import io
import httpx
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from e2e_phase2 import run_browser


def check(url,db,officer,reviewer):
    with sync_playwright() as p:
        browser=p.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        citizen=browser.new_page(viewport={"width":390,"height":844})
        desk=browser.new_page()
        errors=[]
        for page in [citizen,desk]:
            page.set_default_timeout(7000)
            page.on("pageerror",lambda exc:errors.append(str(exc)))
        citizen.goto(url+"/#report")
        citizen.locator("#complaint").fill("डाकघर के पीछे नीले फाटक पर पानी की पाइप फटी है।")
        citizen.locator("#lgd-location").select_option("municipal_corporation-249234")
        image=io.BytesIO()
        Image.new("RGB",(16,16),"teal").save(image,"PNG")
        citizen.get_by_label("Attach a photo",exact=False).set_input_files({"name":"pipe.png","mimeType":"image/png","buffer":image.getvalue()})
        citizen.get_by_role("button",name="शिकायत भेजें").click()
        expect(citizen.get_by_text("Limited rules fallback",exact=False)).to_be_visible()
        citizen.get_by_text("Add evidence or photo",exact=True).click()
        citizen.get_by_label("Evidence description").fill("Blue gate marker on the pipe.")
        citizen.get_by_role("button",name="Save evidence").click()
        expect(citizen.get_by_text("Evidence saved to your case timeline.")).to_be_visible()
        citizen.get_by_role("link",name="My complaints · Timeline and feedback").click()
        expect(citizen.get_by_text("Blue gate marker on the pipe.",exact=True)).to_be_visible()
        citizen.get_by_role("button",name="View photo").click()
        expect(citizen.get_by_alt_text("Submitted case evidence")).to_be_visible()
        desk.goto(url+"/#desk")
        desk.get_by_label("Department or staff access token").fill(officer)
        desk.get_by_role("button",name="Open workspace").click()
        desk.get_by_label("Responsible officer or team").fill("Water crew")
        desk.get_by_label("Action note").fill("Accepted the reported pipe repair.")
        desk.get_by_role("button",name="Save incident action").click()
        expect(desk.get_by_label("Action note")).to_have_value("")
        desk.get_by_label("Incident action").select_option("progress")
        desk.get_by_label("Action note").fill("Crew inspected the broken joint.")
        desk.get_by_role("button",name="Save incident action").click()
        expect(desk.get_by_text("Crew inspected the broken joint.",exact=True)).to_be_visible()
        desk.get_by_label("Incident action").select_option("resolve")
        desk.get_by_label("Evidence description").fill("Repaired joint passed field pressure test.")
        desk.get_by_role("button",name="Save evidence").click()
        expect(desk.get_by_label("Completion evidence")).not_to_have_value("")
        desk.get_by_label("Action note").fill("Repair complete. Please check the water supply.")
        with desk.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/action")) as submitted:
            desk.get_by_role("button",name="Save incident action").click()
        assert submitted.value.ok
        expect(desk.get_by_text("Repair complete. Please check the water supply.",exact=True)).to_be_visible()
        citizen.get_by_role("button",name="Refresh timeline").click()
        citizen.get_by_label("Resolution feedback").fill("Water is running again.")
        citizen.get_by_role("button",name="Submit feedback").click()
        expect(citizen.get_by_text("feedback confirmed",exact=True)).to_be_visible()
        desk.get_by_role("button",name="Sign out").click()
        desk.get_by_label("Department or staff access token").fill(reviewer)
        desk.get_by_role("button",name="Open workspace").click()
        desk.get_by_text("Review Jan Samman contribution",exact=True).click()
        desk.get_by_label("Useful citizen evidence").select_option(index=1)
        desk.get_by_label("Verification reason").fill("The landmark evidence identified the work site.")
        desk.get_by_role("button",name="Approve contribution (reviewer)").click()
        expect(desk.get_by_text("Verified contribution · 5 points",exact=True)).to_be_visible()
        citizen.get_by_role("button",name="Refresh timeline").click()
        expect(citizen.get_by_text("Jan Samman · Verified contributor")).to_be_visible()
        desk.goto(url+"/#state")
        expect(desk.get_by_role("heading",name="State command centre")).to_be_visible()
        expect(desk.get_by_label("State reviewer access token")).to_have_count(0)
        desk.get_by_label("Event or case").fill("recognition_approved")
        desk.get_by_role("button",name="Search audit").click()
        expect(desk.get_by_role("button",name="Export displayed events (1)")).to_be_visible()
        # Start a fresh incident after the submitted repair. Its work revision starts below the old one.
        with httpx.Client(base_url=url+"/api",headers={"Authorization":"Bearer "+officer}) as api:
            row,=api.get("/officer/cases").json()
            d=row["current"]
            split=api.post("/officer/cases/"+row["id"]+"/decision",json={"revision":row["revision"],
                "category":d["category"],"department":d["suggested_department"],"urgency":d["urgency"],
                "link_action":"separate","reason":"Follow-up inspection identified a separate pipe."})
            split.raise_for_status()
        citizen.bring_to_front()
        expect(citizen.get_by_text("new",exact=True).first).to_be_visible(timeout=26000)
        expect(citizen.get_by_text("Water is running again.",exact=False).first).to_be_visible()
        assert not errors,errors
        browser.close()


if __name__=="__main__":
    run_browser(check)
    print("PASS: mobile intake, evidence, receipt, assignment, field work, completion evidence, feedback, recognition, state dashboard and audit.")
