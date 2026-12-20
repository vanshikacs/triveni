"""Check public and role-gated routes, responsive sizing, offline recovery and static-only caching."""
import os
import re
import secrets
from uuid import uuid4

import httpx
from playwright.sync_api import expect, sync_playwright

from e2e_phase2 import run_browser

WIDTHS=(320,360,390,412,768,1024,1440)


def check(url,db,officer,reviewer):
    owner=secrets.token_urlsafe(32)
    response=httpx.post(url+"/api/cases",headers={"X-Case-Token":owner},json={"request_id":str(uuid4()),
        "text":"Smoke and flames near the transformer at the blue gate.","location_id":"municipal_corporation-249234",
        "location":"GPS 26.85, 80.95"})
    response.raise_for_status()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        ctx=browser.new_context()
        page=ctx.new_page()
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.set_default_timeout(8000)
        page.goto(url)
        page.evaluate("navigator.serviceWorker.ready")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        manifest=page.evaluate("fetch('./manifest.webmanifest').then(r=>r.json())")
        assert manifest["display"]=="standalone" and len(manifest["icons"])>=2

        def inspect(key):
            over=page.evaluate("""() => document.documentElement.scrollWidth > innerWidth+1""")
            if over:
                offenders=page.evaluate("""() => [...document.querySelectorAll('main *')].filter(e=>
                    e.getBoundingClientRect().right>innerWidth+1 && getComputedStyle(e).position!=='absolute')
                    .slice(0,8).map(e=>[e.tagName,e.className,Math.ceil(e.getBoundingClientRect().right)])""")
                raise AssertionError((key,page.viewport_size,offenders))

        def route(key,selector):
            page.evaluate("(hash)=>location.hash=hash",key)
            page.locator(f'main[data-route="{key}"]').wait_for()
            page.locator(selector).first.wait_for()

        public={"home":".citizen-hero","report":"#complaint","history":"input[type=file]","locations":"main h1","messages":".mail-index","help":"main input[type=search]",
                "samman":"main .honour-card","profile":"main .profile","samples":"main select",
                "walkthroughReport":"#complaint","walkthroughCommand":"main table"}
        for width in WIDTHS:
            page.set_viewport_size({"width":width,"height":850})
            for key,selector in public.items():
                route(key,selector)
                inspect(key)
            if width<901:
                expect(page.get_by_role("navigation",name="Citizen mobile navigation")).to_be_visible()
                assert page.locator(".bottom-nav a").first.bounding_box()["height"]>=48
        route("map",".signin-panel")
        expect(page.locator("main iframe")).to_have_count(0)
        page.get_by_label("Department or staff access token").fill(reviewer)
        page.get_by_role("button",name="Open workspace").click()
        expect(page.get_by_role("button",name="Load OpenStreetMap")).to_be_visible()
        page.route("https://tile.openstreetmap.org/**",lambda route:route.abort())
        page.get_by_role("button",name="Load OpenStreetMap").click()
        expect(page.get_by_role("region",name="Incident Map",exact=True).locator(".leaflet-container")).to_be_visible()
        expect(page.locator(".vera-marker")).to_have_count(1)
        expect(page.get_by_text("Street tiles unavailable.",exact=False)).to_be_visible()
        secure={"overview":".metric-grid","command":"main fieldset","priority":".queue-card","desk":".action-panel",
                "orchestrator":".v-columns","relay":".mail-index","updates":".mail-index","messages":".mail-index","analytics":".v-metrics",
                "map":".geo-workspace","authorities":".authority-grid","audit":"main input[type=datetime-local]",
                "reports":".v-table-scroll","state":"main .panel","samman":"main .honour-card","health":".authority-grid"}
        for width in WIDTHS:
            page.set_viewport_size({"width":width,"height":850})
            for key,selector in secure.items():
                route(key,selector)
                inspect(key)
        page.set_viewport_size({"width":1440,"height":900})
        page.get_by_role("button",name="Sign out",exact=True).click()
        route("home",".citizen-hero")
        page.get_by_label("Interface language").select_option("hi")
        expect(page.get_by_role("heading",name="नागरिक डैशबोर्ड")).to_be_visible()
        page.get_by_label("Interface language").select_option("en")
        route("report","#complaint")
        page.locator("#complaint").fill("Offline draft to recover")
        page.get_by_label("Save my unsent text").check()
        ctx.set_offline(True)
        page.locator("form[aria-label='Complaint form'] button[type=submit]").click()
        page.get_by_role("button",name="Register for officer review").click()
        expect(page.get_by_text("Submission unconfirmed")).to_be_visible()
        expect(page.get_by_text("Complaint received",exact=True)).to_have_count(0)
        page.reload()
        expect(page.locator("#draft")).to_have_value("Offline draft to recover")
        page.locator("#draft").fill("Restored private draft")
        page.locator("#save").click()
        ctx.set_offline(False)
        page.locator("#retry").click()
        expect(page.locator("#complaint")).to_have_value("Restored private draft")
        keys=page.evaluate("""async()=> (await Promise.all((await caches.keys()).map(async name=>
             (await (await caches.open(name)).keys()).map(req=>new URL(req.url).pathname)))).flat()""")
        assert "/offline.html" in keys and not any("/api/" in path for path in keys)
        device=browser.new_context(viewport={"width":360,"height":800},is_mobile=True,has_touch=True)
        phone=device.new_page()
        phone.add_init_script("""window.SpeechRecognition=class {start(){setTimeout(()=>this.onerror?.({error:'not-allowed'}),30)} stop(){}};
            Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition:(ok,fail)=>fail({code:1})}});""")
        phone.goto(url)
        phone.locator(".citizen-hero").get_by_role("link",name="Report an Issue").click()
        phone.get_by_role("button",name="Speak to TRIVENI").click()
        expect(phone.get_by_text("Microphone access failed.",exact=False)).to_be_visible()
        phone.get_by_role("button",name="Enter the location first").click()
        phone.get_by_role("button",name="Use my GPS location").click()
        expect(phone.get_by_text("Location unavailable. Enter your address or landmark.")).to_be_visible()
        expect(phone.locator("#loc")).to_be_editable()
        phone.goto(url+"/#report/photo")
        expect(phone.locator("input[capture=environment]")).to_have_count(1)
        expect(phone.get_by_text("Open camera",exact=True)).to_be_in_viewport()
        expect(phone.get_by_text("Upload photo",exact=True)).to_be_in_viewport()
        assert not errors,errors
        browser.close()
    print("PASS: seven widths from 320 to 1440, public/staff routes, role gate, language control, manifest, offline draft and cache isolation.")


if __name__=="__main__":
    run_browser(check)
