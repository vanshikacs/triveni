"""Exercise both map roles against disposable casework. All map tiles stay local to the test."""
import base64
from datetime import date,timedelta
import json
import os
from pathlib import Path
import secrets
import time
from uuid import uuid4
import httpx
from playwright.sync_api import expect,sync_playwright
from e2e_phase2 import run_browser

def check(url,db,officer,reviewer):
    admin={"Authorization":"Bearer "+reviewer}
    medical=secrets.token_hex(24)
    os.environ["TRIVENI_DESK_ACCOUNTS"]=json.dumps({"hospital":{"department":"TRV-health","token":medical}})
    folder=Path(db).parent
    fixture=dict(location_id="municipal_corporation-249234",public_listing=True,demonstration=True,
        source="https://example.invalid/exercise",verified_until=int(time.time())+86400)
    data=[dict(fixture,name="Exercise police office",kind="police",department_id="TRV-police",lat=26.850,lon=80.946),
          dict(fixture,name="Exercise support hospital",kind="hospital",department_id="TRV-health",lat=26.855,lon=80.955)]
    path=folder/"offices.json";path.write_text(json.dumps(data));os.environ["TRIVENI_RESOURCE_DIRECTORY"]=str(path)
    api=httpx.Client(base_url=url+"/api",trust_env=False)
    def post(path,body,headers):
        result=api.post(path,json=body,headers=headers);assert result.is_success,(path,result.text);return result.json()
    def submit(text,lat,lon):
        ticket=dict(request_id=str(uuid4()),token=secrets.token_hex(24))
        h={"X-Case-Token":ticket["token"]}
        row=post("/cases",dict(request_id=ticket["request_id"],text=text,location=f"Exercise landmark GPS {lat}, {lon}",location_id=fixture["location_id"]),h)
        cid=row["id"];post("/cases/"+cid+"/process",{},h)
        return cid,ticket
    cid,ticket=submit("A road accident at the exercise market. Two people are badly injured.",26.848,80.948)
    report=api.get("/cases/"+cid,headers={"X-Case-Token":ticket["token"]}).json()
    post("/officer/cases/"+cid+"/decision",dict(revision=report["revision"],category="police",urgency="P1",department="TRV-police",reason="Reviewed the collision and assigned the police desk."),admin)
    invitation=post("/officer/cases/"+cid+"/assistance",dict(department="TRV-health",reason="The incident requires medical consultation."),admin)
    post("/officer/assistance/"+invitation["id"],dict(state="acknowledged",reason="Exercise hospital joined the incident."),{"Authorization":"Bearer "+medical})
    for n,(band,lat,lon) in enumerate([("P2",26.8483,80.9483),("P3",26.8486,80.9486),("P3",26.849,80.949),("P4",26.8495,80.9495)]):
        rid,r=submit("A broken water pipe at exercise gate "+str(n),lat,lon)
        rev=api.get("/cases/"+rid,headers={"X-Case-Token":r["token"]}).json()["revision"]
        post("/officer/cases/"+rid+"/decision",dict(revision=rev,category="water",urgency=band,department="TRV-water-urban",reason="Reviewed the urgency and distinct maintenance site."),admin)
        if n==1:
            linked,proof=submit("The same broken water pipe at exercise gate 1.",lat,lon)
            duplicate=api.get("/cases/"+linked,headers={"X-Case-Token":proof["token"]}).json()
            incident=api.get("/cases/"+rid,headers={"X-Case-Token":r["token"]}).json()["incident_id"]
            post("/officer/cases/"+linked+"/decision",dict(revision=duplicate["revision"],category="water",urgency=band,
                department="TRV-water-urban",incident_id=incident,reason="Reviewed both reports of the pipe at gate 1."),admin)
    auth_points=api.get("/geography",headers=admin).json()["points"]
    assert len(auth_points)==5 and sum(p["complaint_count"] for p in auth_points)==6
    public=api.get("/geography").json()["points"]
    assert len(public)==1 and public[0]["incident_count"]==3 and public[0]["complaint_count"]==4 and cid not in json.dumps(public)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER","msedge"))
        context=browser.new_context(viewport={"width":1300,"height":860},geolocation={"latitude":26.849,"longitude":80.947},permissions=["geolocation"],service_workers="block")
        page=context.new_page();errors=[];calls=[]
        def capture(err):
            errors.append(str(err));print("Map browser error",err,flush=True)
        page.on("pageerror",capture)
        page.on("console",lambda msg:print("Map console",msg.text[:2000],flush=True) if msg.type=="error" and not msg.text.startswith("Failed to load resource") else None)
        page.on("request",lambda r:calls.append(r.url))
        # Confirm attribution/rendering and recovery without querying the public tile service.
        tiles={"fail":True}
        tile=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jHXsAAAAASUVORK5CYII=")
        context.route("**/tile.openstreetmap.org/**",lambda r:r.abort() if tiles["fail"] else r.fulfill(body=tile,content_type="image/png"))
        page.goto(url);page.evaluate("(r)=>sessionStorage.setItem('triveni-case-wallet-v1',JSON.stringify([r]))",ticket)
        page.goto(url+"/#locations/"+cid);panel=page.locator(".geo-workspace")
        expect(panel.get_by_role("heading",name="Incident Map")).to_be_visible()
        expect(panel.get_by_role("link",name="View complaint")).to_have_attribute("href","#history/"+cid)
        expect(panel.get_by_role("link",name="Messages")).to_have_attribute("href","#messages/"+cid)
        expect(panel.get_by_text("Supporting",exact=True)).to_be_visible()
        panel.get_by_role("button",name="Load OpenStreetMap").click()
        expect(panel.locator(".geo-facility.primary")).to_have_count(1);expect(panel.locator(".geo-facility.supporting")).to_have_count(1)
        expect(panel.locator(".map-distance-label")).to_have_count(2)
        for o in next(p for p in auth_points if p["case_id"]==cid)["offices"]:
            m=o["distance_m"];distance=f"{m} m" if m<1000 else f"{m/1000:.1f} km"
            expect(panel.locator(".map-distance-label").get_by_text(distance+" · straight-line",exact=True)).to_be_visible()
        expect(panel.get_by_text("Street tiles unavailable",exact=False)).to_be_visible()
        tiles["fail"]=False;panel.get_by_role("button",name="Retry tiles").click()
        expect(panel.locator(".leaflet-tile-loaded").first).to_be_visible()
        expect(panel.get_by_role("link",name="OpenStreetMap contributors")).to_be_visible()
        page.evaluate("window.firstMap=document.querySelector('.leaflet-container'); window.firstMapId=window.firstMap._leaflet_id")
        panel.get_by_text("Filters",exact=True).click();panel.get_by_label("Incident visibility").select_option("mine")
        expect(panel.locator(".atlas-meta strong")).to_have_text("1 distinct incident · 1 complaint")
        panel.get_by_role("button",name="Reset filters").click()
        panel.get_by_role("button",name="Heatmap",exact=True).click()
        canvas=panel.locator("canvas.map-density");expect(canvas).to_be_visible()
        def pixels():return canvas.evaluate("c=>c.toDataURL()")
        def expect_density():
            page.wait_for_function("""() => {
                const canvas = document.querySelector('canvas.map-density');
                return canvas?.width && canvas.height &&
                    canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data.some(v=>v);
            }""")
        expect_density()
        for key in ("intensity","radius","threshold","opacity"):
            before=pixels();slider=panel.get_by_role("slider",name=key,exact=True)
            slider.press("End")
            if key=="opacity":expect(canvas).to_have_css("opacity","1")
            else:page.wait_for_function("before=>document.querySelector('canvas.map-density').toDataURL()!==before",arg=before)
        panel.get_by_role("button",name="Reset adjustments").click()
        page.wait_for_function("document.querySelector('canvas.map-density').style.opacity==='0.82'")
        baseline=pixels()
        panel.get_by_label("Density measure").select_option("complaints")
        page.wait_for_function("before=>document.querySelector('canvas.map-density').toDataURL()!==before",arg=baseline)
        panel.get_by_label("Density measure").select_option("severity");expect(panel).to_contain_text("weighted by its assessed severity")
        panel.get_by_label("Density measure").select_option("complaints");expect(panel).to_contain_text("linked complaint contributes")
        panel.get_by_label("Issue category").select_option("accident")
        expect(panel.locator(".atlas-meta strong")).to_contain_text("1 distinct")
        panel.get_by_label("Reporting period").select_option("custom")
        past=str(date.today()-timedelta(days=10));panel.get_by_label("Start date").fill(past);panel.get_by_label("End date").fill(past)
        expect(panel.get_by_text("No hotspots for these filters.")).to_be_visible()
        panel.get_by_role("button",name="Reset filters").click();expect(panel.locator(".geo-row").first).to_be_visible()
        panel.locator(".geo-row").first.click()
        assert not errors,errors
        assert panel.get_by_role("button",name="Departments",exact=True).count(), (page.url,page.evaluate("document.body.innerText.slice(0,1500)"))
        panel.get_by_role("button",name="Departments",exact=True).click()
        panel.get_by_label("Search departments").fill("hospital");expect(panel.locator(".geo-facility")).to_have_count(1)
        panel.locator(".geo-facility").click();expect(panel.locator(".office-detail h2")).to_have_text("Exercise support hospital")
        expect(panel.locator(".geo-row[aria-pressed=true]")).to_contain_text("Exercise support hospital")
        expect(panel.get_by_role("link",name="Get directions")).to_have_count(0)
        panel.get_by_role("button",name="Reset search").click();panel.get_by_label("Office category").select_option("police")
        panel.locator("button.geo-row").click();expect(panel.locator(".geo-facility.chosen")).to_have_attribute("title", "Exercise police office · fictional office")
        panel.get_by_role("button",name="My location",exact=True).click();expect(panel).to_contain_text("Using your device location")
        panel.get_by_role("button",name="Find nearest listed office").click();expect(panel.locator(".office-detail")).to_contain_text("straight-line")
        page.evaluate("Object.defineProperty(navigator,'geolocation',{configurable:true,value:{getCurrentPosition:(ok,fail)=>fail({code:1})}})")
        panel.get_by_role("button",name="My location",exact=True).click();expect(panel).to_contain_text("Location unavailable")
        panel.get_by_role("button",name="Choose a pin").click();panel.locator(".leaflet-container").click(position={"x":100,"y":110})
        expect(panel).to_contain_text("Distances use your selected pin")
        assert page.evaluate("window.firstMap===document.querySelector('.leaflet-container') && window.firstMap._leaflet_id===window.firstMapId")
        assert not any("/api/officer/" in u for u in calls)
        for w in (360,390,412):
            page.set_viewport_size({"width":w,"height":820})
            expect(panel.locator(".drawer-handle")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),w
        panel.locator(".drawer-handle").click();expect(panel.locator(".drawer-content")).to_be_hidden()
        panel.locator(".drawer-handle").click();expect(panel.locator(".drawer-content")).to_be_visible()
        page.set_viewport_size({"width":1300,"height":860});page.goto(url+"/#overview")
        expect(panel).to_have_count(0)
        page.get_by_label("Department or staff access token").fill(reviewer);page.get_by_role("button",name="Open workspace").click()
        expect(panel.get_by_role("heading",name="Incident Map",level=2)).to_be_visible()
        expect(panel.locator(".atlas-meta strong")).to_contain_text("5 distinct")
        panel.get_by_role("button",name="Load OpenStreetMap").click()
        expect(page.locator(".leaflet-container")).to_have_count(1)
        panel.get_by_role("button",name="Heatmap",exact=True).click()
        expect(panel.locator("canvas.map-density")).to_be_visible()
        expect_density()
        panel.get_by_role("button",name="Departments",exact=True).click()
        expect(panel.locator(".geo-facility")).to_have_count(2)
        panel.get_by_role("button",name="Incidents",exact=True).click()
        water=next(p for p in auth_points if p["priority"]=="P4")
        panel.locator("button.geo-row").filter(has_text="Low").click()
        timeline=page.locator("section.v-panel").filter(has=page.get_by_role("heading",name="Operational incident timeline"))
        expect(timeline.get_by_role("link",name=water["case_id"])).to_have_attribute("href","#desk/"+water["case_id"])
        with page.expect_response(lambda response:"/api/geography?" in response.url and response.ok):
            page.get_by_role("button",name="Refresh incidents").click()
        page.get_by_role("link",name="Open full incident map",exact=False).click()
        expect(page).to_have_url(url+"/#map/"+water["case_id"])
        expect(panel.get_by_role("link",name="Operational timeline")).to_have_attribute("href","#desk/"+water["case_id"])
        page.locator(".sidebar").get_by_role("link",name="Incident Map",exact=True).click()
        panel.get_by_role("button",name="Load OpenStreetMap").click()
        expect(panel.locator(".atlas-meta strong")).to_contain_text("5 distinct")
        panel.get_by_text("Filters",exact=True).click()
        for level in ("P1","P2","P3","P4"):
            panel.get_by_label("Severity",exact=True).select_option(level)
            expect(panel.locator(".vera-marker."+level).first).to_be_visible()
            assert panel.locator(".vera-marker."+level).first.evaluate("el=>getComputedStyle(el).backgroundColor")=={"P1":"rgb(187, 35, 66)","P2":"rgb(180, 82, 18)","P3":"rgb(153, 104, 16)","P4":"rgb(54, 121, 93)"}[level]
        panel.get_by_role("button",name="Reset filters").click();expect(panel.locator(".atlas-meta strong")).to_contain_text("5 distinct")
        for _ in range(4):panel.get_by_role("button",name="Zoom out").click()
        cluster=panel.locator(".geo-cluster").first;expect(cluster).to_have_text("5")
        assert "1 Critical" in cluster.get_attribute("title");cluster.click()
        expect(panel.get_by_role("heading",name="Selected cluster")).to_be_visible()
        for _ in range(10):
            if panel.locator(".vera-marker").count()==5:break
            zoom=panel.get_by_role("button",name="Zoom in")
            if zoom.get_attribute("aria-disabled")=="true":break
            zoom.click()
        expect(panel.locator(".vera-marker")).to_have_count(5)
        panel.get_by_role("button",name="Heatmap",exact=True).click()
        expect(panel.get_by_role("link",name="Quarterly root-cause analysis",exact=False)).to_be_visible()
        # A different department has no primary cases here and still gets its map and office directory.
        desk=browser.new_page(viewport={"width":390,"height":844},service_workers="block")
        desk.route("**/tile.openstreetmap.org/**",lambda route:route.abort())
        desk.goto(url+"/#overview")
        desk.get_by_label("Department or staff access token").fill(medical)
        desk.get_by_role("button",name="Open workspace").click()
        scoped=desk.get_by_role("region",name="Incident Map",exact=True)
        expect(scoped.get_by_text("No mappable incidents for these filters.")).to_be_visible()
        expect(scoped.locator("button.geo-row")).to_have_count(0)
        scoped.get_by_role("button",name="Departments",exact=True).click()
        expect(scoped.locator("button.geo-row").filter(has_text="Exercise support hospital")).to_be_visible()
        assert desk.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        desk.close()
        phone=browser.new_context(**pw.devices["Pixel 7"],service_workers="block")
        phone.route("**/tile.openstreetmap.org/**",lambda route:route.abort())
        mobile=phone.new_page();mobile.goto(url+"/#locations")
        mobile.get_by_role("button",name="Departments",exact=True).tap()
        mobile.get_by_label("Search departments").fill("hospital")
        mobile.locator(".drawer-content .geo-row").tap()
        expect(mobile.locator(".office-detail")).to_contain_text("Exercise support hospital")
        assert mobile.evaluate("navigator.maxTouchPoints>0 && document.documentElement.scrollWidth<=innerWidth+1")
        phone.close()
        assert not errors,errors
        browser.close()
    api.close()

if __name__=="__main__":
    run_browser(check)
    print("PASS: citizen and staff map, scoped records, clusters and severity, primary/support distances, heat controls, filters, offices, permissions, tile recovery and Android viewport sizes.")
