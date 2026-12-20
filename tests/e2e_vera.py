"""Browser acceptance of the screenshot routes and durable JanVaani exercise."""
import os
from pathlib import Path
from playwright.sync_api import expect,sync_playwright
from e2e_phase2 import run_browser

def check(url,db,officer,reviewer):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER"))
        page=browser.new_page(viewport={"width":1600,"height":900})
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.route("https://tile.openstreetmap.org/**",lambda route:route.abort())
        page.goto(url+"/#vera/overview")
        expect(page.locator("h1")).to_have_text("Department overview")
        expect(page.locator(".v-metrics article").first).to_contain_text("4")
        page.get_by_role("link",name="Incidents",exact=True).click()
        expect(page.locator(".queue-card")).to_have_count(6)
        page.get_by_role("button",name="Critical",exact=True).click()
        expect(page.locator(".queue-card")).to_have_count(4)
        page.get_by_role("button",name="Table View").click()
        expect(page.locator("tbody tr")).to_have_count(4)
        page.get_by_role("link",name="VR-1111",exact=True).click()
        expect(page.locator("main h1")).to_contain_text("Orchestrator")
        page.get_by_role("button",name="Simulate approval").first.click()
        expect(page.locator(".v-timeline")).to_contain_text("Exercise approval")
        page.goto(url+"/#vera/updates/VR-1111")
        page.get_by_label("Incident update",exact=True).fill("Exercise field evidence received.")
        page.get_by_role("button",name="Post",exact=True).click()
        page.reload();expect(page.locator(".v-feed")).to_contain_text("Exercise field evidence received.")
        page.goto(url+"/#vera/map/VR-1111");expect(page.locator(".vera-marker")).to_have_count(6)
        page.get_by_label("Map severity").select_option("Critical");expect(page.locator(".vera-marker")).to_have_count(4)
        page.get_by_role("button",name="Timeline",exact=True).click();expect(page.locator(".v-timeline")).to_be_visible()
        page.goto(url+"/#vera/rooms/VR-1111");page.get_by_role("button",name="Join exercise room").click()
        expect(page.get_by_role("button",name="Joined exercise room")).to_be_disabled()
        page.goto(url+"/#vera/authorities");page.get_by_label("Find an authority").fill("water");expect(page.locator(".v-authority")).to_have_count(2)
        page.goto(url+"/#vera/reports");page.get_by_label("Search incidents").fill("VR-1111")
        with page.expect_download() as capture:page.get_by_role("button",name="Export CSV (1)").click()
        export=Path(capture.value.path()).read_text(encoding="utf-8-sig")
        assert "VR-1111" in export and "VR-2222" not in export
        for width in (360,390,412,768,1024,1440):
            page.set_viewport_size({"width":width,"height":820})
            for view in ("overview","priority","orchestrator","updates","map","rooms","authorities","reports","analytics"):
                page.goto(url+"/#vera/"+view);expect(page.locator("main h1")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(view,width)
        page.goto(url+"/#janvaani")
        page.get_by_text("Demo Channel Exercise",exact=True).click()
        page.get_by_label("Your message").fill("A water pipe is leaking near the fictional market.")
        page.get_by_role("button",name="Send",exact=True).click();page.get_by_role("button",name="1 · Confirm").click()
        expect(page.locator(".channel-card [role=status]")).to_contain_text("Complaint registered")
        page.get_by_role("button",name="2 · Check status").click()
        expect(page.locator(".channel-card [role=status]")).to_contain_text("Case TC-")
        # A local WAV exercises native audio playback and the real unconfigured provider path.
        import io,wave
        sample=io.BytesIO()
        with wave.open(sample,"wb") as clip:
            clip.setparams((1,2,8000,800,"NONE","not compressed"))
            clip.writeframes(bytes(1600))
        page.get_by_role("link",name="Open voice reporting").click()
        page.locator('input[type=file][accept*="audio"]').set_input_files({"name":"exercise.wav","mimeType":"audio/wav","buffer":sample.getvalue()})
        expect(page.locator("audio")).to_be_visible()
        page.get_by_label("Send this clip",exact=False).check()
        with page.expect_response(lambda r:"/janvaani/transcribe" in r.url) as transcription:
            page.get_by_role("button",name="Transcribe recording").click()
        assert transcription.value.status==503
        expect(page.get_by_role("alert").filter(has_text="TRIVENI_STT_API_KEY")).to_be_visible()
        expect(page.locator("audio")).to_be_visible()
        import httpx,secrets
        from uuid import uuid4
        owner={"X-Case-Token":secrets.token_hex(24)}
        created=httpx.post(url+"/api/cases",headers=owner,json={"request_id":str(uuid4()),
            "text":"Smoke and flames inside the market shop.","location_id":"municipal_corporation-249234"})
        created.raise_for_status();cid=created.json()["id"]
        page.goto(url+"/#overview")
        page.get_by_label("Department or staff access token").fill(reviewer)
        page.get_by_role("button",name="Open workspace").click()
        expect(page.locator(".v-metrics article").first).to_contain_text("1")
        page.goto(url+"/#updates/"+cid)
        page.get_by_label("Incident update",exact=True).fill("Staff verified the report location.")
        page.get_by_role("button",name="Post",exact=True).click()
        expect(page.locator("main")).to_contain_text("Staff verified the report location.")
        saved=httpx.get(url+"/api/cases/"+cid+"/timeline",headers=owner).json()
        assert any(e["kind"]=="department_update" and e["note"]=="Staff verified the report location." for e in saved["timeline"])
        page.get_by_role("button",name="Notifications",exact=True).click()
        expect(page.get_by_role("dialog")).to_contain_text(cid)
        page.get_by_role("button",name="Acknowledge",exact=True).first.click()
        expect(page.get_by_role("dialog").get_by_text("Acknowledged",exact=True).first).to_be_visible()
        page.goto(url+"/#reports")
        with page.expect_download() as captured:
            page.get_by_role("button",name="Export JSON").click()
        import json
        exported=json.loads(Path(captured.value.path()).read_text(encoding="utf8"))
        assert len(exported)==1 and exported[0]["incident_id"]==saved["work"]["incident_id"]
        assert not errors,errors
        browser.close()

if __name__=="__main__":
    run_browser(check)
    print("PASS: nine VERA screens, filters, case selection, approvals, messages, map, rooms, CSV, six viewport sizes and channel registration.")
