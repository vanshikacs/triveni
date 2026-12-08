"""Cold navigation, installability, keyboard entry and emulated mobile input recovery."""
import json
import os
import tempfile
from playwright.sync_api import expect, sync_playwright

from e2e_phase2 import register_report, run_browser


def check(url,db,officer,reviewer):
    with tempfile.TemporaryDirectory() as profile,sync_playwright() as pw:
        ctx=pw.chromium.launch_persistent_context(profile,channel=os.environ.get("TRIVENI_TEST_BROWSER"),
            viewport={"width":412,"height":915},is_mobile=True,has_touch=True,
            permissions=["geolocation"],geolocation={"latitude":26.85,"longitude":80.95,"accuracy":35})
        page=ctx.pages[0]
        cdp=ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled",{"cacheDisabled":True})
        cdp.send("Network.setBypassServiceWorker",{"bypass":True})
        page.add_init_script("""window.SpeechRecognition=class {
            start(){setTimeout(()=>{this.onresult?.({results:[[{transcript:'The water pipe is leaking at the blue gate.'}]]});
                    this.onend?.()},50)} stop(){}
        }""")
        timings={}
        for label,latency,rate in [("loopback",0,-1),("limited_network",150,200000)]:
            cdp.send("Network.emulateNetworkConditions",{"offline":False,"latency":latency,
                     "downloadThroughput":rate,"uploadThroughput":rate})
            page.goto(url)
            expect(page.locator(".citizen-hero").get_by_role("link",name="Report an Issue")).to_be_visible()
            timings[label]=page.evaluate("""() => {const n=performance.getEntriesByType('navigation')[0];
                return {dom_ms:Math.round(n.domContentLoadedEventEnd),load_ms:Math.round(n.loadEventEnd),
                        home_visible_ms:Math.round(performance.now())}}""")
        print("Home navigation measurements (ms):",json.dumps(timings))
        cdp.send("Network.setBypassServiceWorker",{"bypass":False})
        page.evaluate("navigator.serviceWorker.ready")
        assert cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]==[]
        page.keyboard.press("Tab")
        expect(page.get_by_role("link",name="Skip to content")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#main")).to_be_focused()
        page.locator(".citizen-hero").get_by_role("link",name="Report an Issue").click()
        page.get_by_role("button",name="Speak to TRIVENI").click()
        expect(page.locator("#complaint")).to_have_value("The water pipe is leaking at the blue gate.")
        page.get_by_role("button",name="Use my GPS location").click()
        expect(page.locator("#loc")).to_have_value("")
        page.get_by_role("button",name="Use device position as incident site").click()
        expect(page.locator("#loc")).to_have_value("GPS 26.85000, 80.95000 (reported accuracy ±35 m)")
        # A transport timeout before acknowledgement must retain a recoverable submission key.
        calls=[]
        def interrupt(route):
            calls.append(route.request.post_data_json["request_id"])
            if len(calls)==1:
                route.abort("timedout")
            else:
                route.continue_()
        page.route("**/api/cases",interrupt)
        submit=page.locator("form[aria-label='Complaint form'] button[type=submit]")
        register_report(page)
        expect(page.get_by_text("Submission unconfirmed")).to_be_visible()
        expect(page.get_by_text("Complaint received",exact=True)).to_have_count(0)
        submit.click()
        expect(page.get_by_text("Complaint received",exact=True)).to_be_visible()
        assert len(calls)==2 and calls[0]==calls[1]
        ctx.close()
    print("PASS: installability, keyboard, slow network, simulated speech input, device coordinates, retry and receipt.")


if __name__=="__main__":
    run_browser(check)
