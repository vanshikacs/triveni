"""Exercise the populated recording workspace only. Restore its private starting snapshot on exit."""
import io
import os
from pathlib import Path
import wave
import httpx
from playwright.sync_api import sync_playwright, expect

URL=os.getenv("TRIVENI_LOCAL_JURY_TEST_URL","http://127.0.0.1:5188").rstrip("/")
from urllib.parse import urlsplit
if urlsplit(URL).hostname not in {"127.0.0.1","localhost"}:raise ValueError("This snapshot test requires a dedicated loopback jury workspace.")
def check_staff_entry(browser):
    page=browser.new_page()
    try:
        page.goto(URL+"/#overview")
        enter=page.get_by_role("button",name="Open demo staff dashboard")
        expect(enter).to_be_visible()
        expect(page.locator("input[type=password]")).to_have_count(0)
        with page.expect_response(lambda r:r.url.endswith("/api/showcase/enter/supervisor")) as session:
            enter.click()
        assert session.value.ok
        expect(page.get_by_role("heading",name="Department overview")).to_be_visible()
        expect(page.get_by_role("region",name="Incident Map",exact=True)).to_be_visible()
    finally:
        page.close()

def check():
    client=httpx.Client(base_url=URL+"/api/",trust_env=False,timeout=25)
    assert client.get("health").json()["fictional_workspace"] is True
    def post(path,headers=None,body=None):
        r=client.post(path,headers=headers,json=body or {});r.raise_for_status();return r.json()
    def get(path,headers=None):
        r=client.get(path,headers=headers);r.raise_for_status();return r.json()
    post("showcase/reset")
    try:
        identity=post("showcase/enter/citizen");owner={"X-Case-Token":identity["active"]["token"]}
        auth={"Authorization":"Bearer "+identity["token"]};staff={"Authorization":"Bearer "+post("showcase/enter/water")["token"]}
        cid="TC-"+identity["active"]["request_id"].replace("-","");path="cases/"+cid
        baseline=get("citizen/contributions",auth)
        multi="TC-"+identity["multi"]["request_id"].replace("-","")
        children=get("cases/"+multi+"/timeline",{"X-Case-Token":identity["multi"]["token"]})["children"]
        assert {c["category"] for c in children}=={"road","water","streetlight"}
        assert len({c["department"] for c in children})==3
        assert get("cases/"+multi+"/spoken-status",{"X-Case-Token":identity["multi"]["token"]})["text"].find("3 of 3")>=0
        assert client.get(path+"/spoken-status").status_code in (403,404)
        assert client.post(path+"/spoken-status",json={"language":"en"}).status_code in (403,404)
        for lang in ("en","hi"):
            r=client.post(path+"/spoken-status",headers=owner,json={"language":lang});r.raise_for_status()
            with wave.open(io.BytesIO(r.content)) as wav:
                assert wav.getnframes()>wav.getframerate() and wav.getnchannels()==1
        errors=[]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel=os.environ.get("TRIVENI_TEST_BROWSER","msedge"))
            check_staff_entry(browser)
            page=browser.new_page(viewport={"width":1280,"height":850});page.set_default_timeout(13000)
            page.on("pageerror",lambda exc:errors.append(str(exc)))
            shots=Path(os.getenv("TRIVENI_JURY_SCREENSHOTS","docs/screenshots"));shots.mkdir(parents=True,exist_ok=True)
            page.goto(URL+"/#samman")
            kpis=page.locator(".honour-kpis strong")
            expect(kpis.first).to_have_text(str(baseline["quality"]["score"]).removesuffix(".0")+"/100")
            expect(kpis.nth(1)).to_have_text(str(baseline["points"]))
            expect(kpis.nth(3)).to_have_text("#"+str(baseline["quality"]["rank"]))
            page.locator(".honour-card").screenshot(path=str(shots/"jury-recognition-light.png"))
            page.evaluate("document.documentElement.dataset.theme='dark'")
            page.locator(".honour-card").screenshot(path=str(shots/"jury-recognition-dark.png"))
            page.set_viewport_size({"width":390,"height":844})
            page.locator(".honour-card").screenshot(path=str(shots/"jury-recognition-mobile.png"))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.set_viewport_size({"width":1280,"height":850})
            page.get_by_role("link",name="Department Leaderboard",exact=True).click()
            expected_champions=[g for g in get("performance")["groups"] if g["rank"]==1]
            expect(page.get_by_role("button",name="All",exact=True)).to_have_attribute("aria-pressed","true")
            expect(page.locator(".rank-unit")).to_have_count(len(expected_champions))
            assert len({g["category"] for g in expected_champions})==4
            for name,key in (("Electricity","power"),("Roads","road"),("Sanitation","sanitation"),("Water","water")):
                with page.expect_response(lambda r:"/api/performance?" in r.url and "category="+key in r.url):
                    page.get_by_role("button",name=name,exact=True).click()
                expect(page.locator(".rank-unit")).to_have_count(4)
                expected=get("performance?category="+key)["groups"][0]
                expect(page.locator(".rank-body strong").first).to_have_text(expected["area"])
            page.get_by_label("District",exact=True).select_option("district-129")
            with page.expect_response(lambda r:"/api/performance?" in r.url and "quarter=20" in r.url) as quarterly:
                page.get_by_label("Reporting period").select_option("quarter")
            expect(page.locator(".rank-unit")).to_have_count(len(quarterly.value.json()["groups"]))
            if not quarterly.value.json()["groups"]:
                page.get_by_label("Reporting period").select_option("90")
                expect(page.locator(".rank-unit")).to_have_count(4)
            page.locator(".performance-card").screenshot(path=str(shots/"jury-departments-dark.png"))
            page.evaluate("document.documentElement.dataset.theme='light'")
            page.locator(".performance-card").screenshot(path=str(shots/"jury-departments-light.png"))
            page.set_viewport_size({"width":390,"height":844})
            page.locator(".performance-card").screenshot(path=str(shots/"jury-departments-mobile.png"))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.goto(URL+"/#history/"+cid)
            page.get_by_role("button",name="Listen to summary / शिकायत की स्थिति सुनें").click()
            controls=page.locator(".case-audio section").first
            controls.get_by_role("button",name="Play",exact=True).click()
            expect(controls.get_by_role("status")).to_contain_text("playing")
            controls.get_by_role("button",name="Pause",exact=True).click()
            expect(controls.get_by_role("status")).to_contain_text("paused")
            controls.get_by_role("button",name="Resume").click();controls.get_by_role("button",name="Replay").click()
            expect(controls.get_by_role("status")).to_contain_text("playing")
            controls.get_by_role("button",name="Stop").click()
            expect(controls.get_by_role("status")).to_contain_text("stopped")
            controls.get_by_role("combobox").select_option("hi")
            expect(controls.locator(".spoken-transcript")).to_contain_text("शिकायत")
            def act(action,**fields):
                rev=get(path+"/timeline",owner)["work"]["revision"]
                post("officer/"+path+"/action",staff,dict(action=action,revision=rev,note="Exercise desk inspected the reported service point.",**fields))
            act("accept");act("progress")
            note="The field crew inspected the village service point."
            msg=post(path+"/communications",staff,dict(channel="official",note=note))
            assert "Work is in progress" in get(path+"/spoken-status",owner)["text"]
            page.goto(URL+"/#messages/"+cid)
            update=page.locator(".thread article").filter(has_text=note)
            expect(update).to_have_count(1,timeout=30000)
            update.get_by_role("button",name="Listen to update").click()
            expect(update.locator(".spoken-transcript")).to_have_text(note)
            update.get_by_role("button",name="Play",exact=True).click();expect(update.get_by_role("status")).to_contain_text("playing")
            page.reload();expect(page.locator(".thread")).to_contain_text(note)
            proof=post(path+"/evidence",staff,dict(caption="Exercise field repair completed at the village service point."))["id"]
            act("resolve",evidence_id=proof)
            assert "submitted completion evidence" in get(path+"/spoken-status",owner)["text"]
            post(path+"/feedback",owner,dict(cycle=1,outcome="confirmed",rating=5,note="I checked the restored service."))
            assert "repair was verified" in get(path+"/spoken-status",owner)["text"]
            assert get("citizen/contributions",auth)["points"]>baseline["points"]
            post(path+"/feedback",owner,dict(cycle=1,outcome="disputed",rating=2,note="The exercise fault returned."))
            assert "reopened" in get(path+"/spoken-status",owner)["text"]
            assert get("citizen/contributions",auth)["points"]==baseline["points"]
            page.get_by_text("Demo environment",exact=True).click()
            page.get_by_role("button",name="Water desk",exact=True).click()
            expect(page).to_have_url(URL+"/#desk/"+cid)
            expect(page.get_by_role("button",name="Save incident action")).to_be_visible()
            page.get_by_text("Department PDF and delivery history",exact=True).click()
            with page.expect_download() as file:
                page.get_by_role("button",name="Download PDF",exact=True).first.click()
            assert Path(file.value.path()).read_bytes().startswith(b"%PDF")
            controls_menu=page.locator(".recording-banner details")
            if controls_menu.get_attribute("open") is None:
                controls_menu.locator("summary").click()
            page.get_by_role("button",name="Exercise supervisor").click()
            expect(page).to_have_url(URL+"/#analytics")
            page.evaluate("location.hash='#evaluation'")
            expect(page.get_by_role("heading",name="Integrity confusion matrix")).to_be_visible()
            expect(page.get_by_text("Verification queue",exact=True)).to_be_visible()
            assert not errors,errors
            browser.close()
        print("PASS: real EN/HI audio, playback controls, scoped official update, child status, repair, reopening, earned rankings, four categories, district and period filters, mobile layout and screenshots.")
    finally:
        post("showcase/reset");client.close()

if __name__=="__main__":check()

