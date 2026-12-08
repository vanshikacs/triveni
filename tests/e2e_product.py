"""Exercise the public jury, new emergency entry and room using the compiled application."""
import os
from playwright.sync_api import expect,sync_playwright
from e2e_phase2 import register_report, run_browser

def check(url,db,officer,reviewer):
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        page=browser.new_page(viewport={"width":390,"height":844},has_touch=True)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url+"/#jury")
        page.get_by_role("button",name="Multilingual grievance and repair").click()
        page.get_by_role("button",name="Submit Hindi report").click()
        expect(page.get_by_text("1 / 5",exact=True)).to_be_visible(timeout=20000)
        page.reload()
        expect(page.get_by_role("button",name="Assign repair crew")).to_be_visible()
        page.get_by_role("button",name="Reset my fictional exercise").click()
        expect(page.get_by_role("button",name="Twelve reports, one pipeline")).to_be_visible()
        page.goto(url+"/#profile")
        page.get_by_label("Appearance").select_option("dark")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme","dark")
        page.get_by_label("Account alias").fill("synthetic_jury")
        page.get_by_label("Passphrase",exact=False).fill("fictional-portal-test-only")
        page.get_by_label("Create a new account").check()
        page.get_by_role("button",name="Continue",exact=True).click()
        expect(page.get_by_text("Recovered receipts",exact=False)).to_be_visible()
        page.goto(url+"/#report/emergency")
        page.locator("#complaint").fill("I need someone to check this site urgently.")
        page.get_by_text("Place an incident pin",exact=True).click()
        page.get_by_label("Incident latitude").fill("26.85")
        page.get_by_label("Incident longitude").fill("80.95")
        page.get_by_role("button",name="Use this incident pin").click()
        assert "citizen-selected pin" in page.locator("#loc").input_value()
        register_report(page)
        expect(page.get_by_text("Complaint received",exact=True)).to_be_visible()
        page.goto(url+"/#history")
        page.get_by_role("link",name="Voice and video",exact=True).click()
        page.get_by_role("button",name="Join private consultation").click()
        page.get_by_label("Consultation message").fill("There are two people at the library gate.")
        page.get_by_role("button",name="Save update").click()
        expect(page.get_by_text("There are two people at the library gate.",exact=True)).to_be_visible()
        page.get_by_role("button",name="End consultation").click()
        expect(page.get_by_role("button",name="Join private consultation")).to_be_visible()
        page.goto(url+"/#samman")
        page.get_by_text("Consented district contributions",exact=True).click()
        expect(page.get_by_text("No public contributions yet.")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors,errors
        browser.close()

if __name__=="__main__":
    run_browser(check)
    print("PASS: guided jury, refresh, reset, dark mode, account, manual SOS, incident pin, RELAY, public recognition.")
