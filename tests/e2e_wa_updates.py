"""Browser-to-signed-webhook verification on a temporary DB with outbound delivery disabled."""
import asyncio
import os
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, patch

import httpx
from playwright.sync_api import expect, sync_playwright
from twilio.request_validator import RequestValidator
from e2e_phase2 import register_report, run_browser


def check(url, db_path, officer, reviewer):
    from server import twilio_wa as wa
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER"))
        page=browser.new_page(viewport={"width":390,"height":844})
        page.goto(url+"/#report")
        page.get_by_text("Receive updates on WhatsApp",exact=True).click()
        page.get_by_role("textbox",name="WhatsApp number").fill("+12025550112")
        consent=page.get_by_label("I agree to receive WhatsApp messages",exact=False)
        expect(consent).not_to_be_checked()
        consent.check()
        page.locator("#complaint").fill("Water is leaking from a pipe near the fictional library gate.")
        location=page.get_by_role("button",name="Enter the location first")
        if location.is_visible():
            location.click()
        page.locator("#lgd-location").select_option("municipal_corporation-249234")
        register_report(page)
        page.get_by_role("button",name="Create verification code").click()
        command=page.locator("details code").inner_text()
        fields=dict(From="whatsapp:+12025550112",To=wa.configured_sender(),AccountSid=os.environ["TWILIO_ACCOUNT_SID"],
                    Body=command,MessageSid="SM"+"1"*32)
        route=wa.BASE+"/inbound"
        sig=RequestValidator(os.environ["TWILIO_AUTH_TOKEN"]).compute_signature("https://exercise.example"+route,fields)
        with httpx.Client(trust_env=False) as client:
            client.post(url+route,data=fields,headers={"X-Twilio-Signature":sig}).raise_for_status()
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(asyncio.run,wa.process_one(None)).result()
        page.get_by_role("button",name="Check verification").click()
        expect(page.get_by_label("Receive complaint-related messages")).to_be_checked()
        page.get_by_role("link",name="My complaints · Timeline and feedback").click()
        page.get_by_text("Receive updates on WhatsApp",exact=True).click()
        toggle=page.get_by_label("Receive complaint-related messages")
        expect(toggle).to_be_checked()
        with page.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/preferences")) as saved:
            toggle.uncheck()
        assert saved.value.ok
        expect(toggle).not_to_be_checked()
        page.reload()
        page.get_by_text("Receive updates on WhatsApp",exact=True).click()
        expect(page.get_by_label("Receive complaint-related messages")).not_to_be_checked()
        page.get_by_text("WhatsApp update history",exact=True).click()
        expect(page.get_by_text("Updates disabled",exact=False)).to_be_visible()
        desk=browser.new_page()
        desk.goto(url+"/#desk")
        desk.get_by_label("Department or staff access token").fill(officer)
        desk.get_by_role("button",name="Open workspace").click()
        desk.get_by_text("Department PDF and delivery history",exact=True).click()
        expect(desk.get_by_role("heading",name="Citizen WhatsApp delivery")).to_be_visible()
        expect(desk.get_by_text("Updates disabled",exact=False)).to_be_visible()
        browser.close()


if __name__=="__main__":
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ,TRIVENI_WHATSAPP_MODE="sandbox",TWILIO_WHATSAPP_FROM="+12025550100",
            TWILIO_ACCOUNT_SID="AC"+"a"*32,TWILIO_AUTH_TOKEN="fixture",TRIVENI_CHANNEL_SECRET="s"*40,
            PUBLIC_BASE_URL="https://exercise.example",TRIVENI_GOV_EMAIL_AUTHORIZED="0"))
        stack.enter_context(patch("server.twilio_wa.drain",new_callable=AsyncMock))
        run_browser(check)
    print("PASS: browser consent, verified number, receipt history, persisted opt-out and staff delivery indicators")
