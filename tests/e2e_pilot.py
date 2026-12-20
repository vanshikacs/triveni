"""A fresh citizen saves a Hindi report with original media, then recovers the account."""
import io
import os
import secrets
import wave
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from e2e_phase2 import register_report, run_browser


def check(url, db, officer, reviewer):
    password=secrets.token_urlsafe(24)
    with sync_playwright() as p:
        browser=p.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        citizen=browser.new_page(viewport={"width":390,"height":844})
        citizen.goto(url+"/#profile")
        citizen.get_by_label("Account alias").fill("pilot_media")
        citizen.get_by_label("Passphrase",exact=False).fill(password)
        citizen.get_by_label("Create a new account").check()
        citizen.get_by_role("button",name="Continue",exact=True).click()
        recovery=citizen.locator("section").filter(has=citizen.get_by_role("heading",name="Save your recovery code")).locator("code").first.inner_text()
        citizen.get_by_role("button",name="I saved the code").click()
        citizen.goto(url+"/#report/voice")
        audio=io.BytesIO()
        with wave.open(audio,"wb") as f:
            f.setparams((1,2,8000,80,"NONE","NONE"));f.writeframes(bytes(160))
        citizen.get_by_label("Or upload an audio clip").set_input_files({"name":"source.wav","mimeType":"audio/wav","buffer":audio.getvalue()})
        citizen.get_by_role("button",name="Attach recording").click()
        citizen.locator("#complaint").fill("पानी की पाइप टूट गई है।")
        citizen.locator("#lgd-location").select_option("municipal_corporation-249234")
        shot=io.BytesIO()
        Image.new("RGB",(8,8)).save(shot,format="PNG")
        citizen.locator("input[type=file][accept='image/jpeg,image/png']").first.set_input_files({"name":"pipe.png","mimeType":"image/png","buffer":shot.getvalue()})
        expect(citizen.get_by_alt_text("Selected complaint photo")).to_be_visible()
        register_report(citizen)
        tracking=citizen.get_by_role("link",name="My complaints · Timeline and feedback")
        expect(tracking).to_be_visible()
        receipt=tracking.get_attribute("href")
        tracking.click()
        citizen.get_by_text("Intake details",exact=True).click()
        citizen.get_by_role("link",name="Play original recording in the private conversation").click()
        citizen.get_by_role("button",name="Private Complaint Conversation",exact=False).click()
        citizen.get_by_role("button",name="Play audio reply").click()
        expect(citizen.locator(".thread audio")).to_be_visible()
        citizen.goto(url+"/#profile")
        citizen.get_by_role("button",name="Sign out and clear tab receipts").click()
        citizen.get_by_role("button",name="Use a recovery code").click()
        citizen.get_by_label("Account alias").fill("pilot_media")
        citizen.get_by_label("New passphrase",exact=False).fill(secrets.token_urlsafe(24))
        citizen.get_by_label("Saved recovery code").fill(recovery)
        citizen.get_by_role("button",name="Reset passphrase").click()
        expect(citizen.get_by_text("Recovered receipts",exact=False)).to_contain_text("1")
        citizen.goto(url+"/"+receipt)
        expect(citizen.get_by_role("heading",name="Citizen-reported")).to_be_visible()
        browser.close()


if __name__=="__main__":
    run_browser(check)
    print("PASS: mobile Hindi submission with original audio and photo, private playback and one-time account recovery.")
