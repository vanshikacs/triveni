"""Check the five connected incidents through a running loopback jury application."""
import argparse
import os
import re
import zlib
import httpx

def check(port):
    expected={"water":("TRV-water-urban","in_progress"),"power":("TRV-power","clarification_required"),"road":("TRV-roads","escalated"),
              "sanitation":("TRV-sanitation","verified"),"traffic":("TRV-police","escalated")}
    with httpx.Client(base_url=f"http://127.0.0.1:{port}/api/",trust_env=False,timeout=40) as client:
        def get(path,headers=None):
            response=client.get(path,headers=headers);response.raise_for_status();return response.json()
        assert get("health").get("fictional_workspace")
        scenes=client.post("showcase/enter/citizen",json={}).json()["featured"]
        admin={"Authorization":"Bearer "+client.post("showcase/enter/supervisor",json={}).json()["token"]}
        assert len(scenes)==5 and {s["slug"] for s in scenes}==set(expected)
        parents=set()
        citizen_ranks=get("citizen/rankings?basis=quality")
        assert citizen_ranks["eligible"] and any(row["rank"]==1 for row in citizen_ranks["rows"])
        ranked={row["category"] for row in get("performance")["groups"] if row["rank"]==1}
        assert {"water","power","road","sanitation"}<=ranked
        for s in scenes:
            dept,status=expected[s["slug"]]
            cid="TC-"+s["request_id"].replace("-","")
            owner={"X-Case-Token":s["token"]}
            details=get("cases/"+cid+"/timeline",owner)
            session=client.post("showcase/enter/case-"+s["slug"],json={})
            session.raise_for_status()
            desk=session.json()
            assert desk["department"]==dept and desk["role"]=="desk"
            scoped={"Authorization":"Bearer "+desk["token"]}
            staff=get("officer/command-center/"+cid,scoped)
            iid=details["case"]["incident_id"];parents.add(iid)
            assert staff["case"]["incident_id"]==iid and staff["work"]["status"]==status
            if s["slug"]=="water":
                assert details["credibility"]["independent_receipts"]==12
            if s["slug"]=="power":
                assert details["case"]["current"]["language"]=="awa" and "live_wire" in details["case"]["safety"]
            if s["slug"]=="road":
                assert details["case"]["current"]["language"]=="bho" and any(e["kind"]=="overdue_repair" for e in details["timeline"])
                evidence=next(e for e in details["evidence"] if e["photo"])
                photo=client.get("cases/"+cid+"/evidence/"+evidence["id"],headers=owner)
                assert photo.status_code==200 and photo.content.startswith(b"\xff\xd8")
            if s["slug"]=="sanitation":
                assert details["credits"] and any(r["outcome"]=="confirmed" for r in details["feedback"])
            if s["slug"]=="traffic":
                assert details["case"]["current"]["urgency"]=="P1" and "road_collision" in details["case"]["safety"]
                assert any(e["kind"]=="assistance_acknowledged" for e in details["timeline"])
                assert any(w["department"]=="TRV-health" and w["state"]=="open" for w in details["required_work"])
            other=next(item for item in scenes if item["slug"]!=s["slug"] and item["slug"]!="traffic")
            other_id="TC-"+other["request_id"].replace("-","")
            assert client.get("officer/command-center/"+other_id,headers=scoped).status_code in (403,404)
            point=get("cases/"+cid+"/map",owner)
            assert point["pin"] and point["department"]==dept and point["office"]["distance_m"]>=0
            comm=get("cases/"+cid+"/communications",owner)["channels"]
            assert comm["private"] and comm["official"]
            history=get("officer/notifications?case_id="+cid,admin)
            assert any(n["department"]==dept for n in history)
            path="officer/cases/"+cid+"/briefs"
            versions=get(path,admin);pdf=client.get(path+"/"+str(versions[0]["version"]),headers=admin)
            pdf.raise_for_status();assert pdf.content.startswith(b"%PDF-")
            if s["slug"] in {"water","power","sanitation"}:
                # The output's embedded Unicode mapping must actually include Devanagari.
                maps=[]
                for block in re.findall(rb"stream\r?\n(.*?)\r?\nendstream",pdf.content,re.S):
                    try:raw=zlib.decompress(block)
                    except zlib.error:raw=block
                    if b"begincmap" in raw:maps.append(raw)
                assert re.search(rb"<09[0-7][0-9A-Fa-f]",b"".join(maps))
            assert client.get(path+"/"+str(versions[0]["version"])).status_code==403
            print(s["slug"],dept,status,len(versions),"versions",pdf.headers["content-type"])
        assert len(parents)==5

def check_browser(port):
    from playwright.sync_api import sync_playwright,expect
    url=f"http://localhost:{port}/"
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=os.getenv("TRIVENI_TEST_BROWSER","msedge"))
        page=browser.new_page()
        page.set_default_timeout(15000)
        page.goto(url+"#home")
        panel=page.get_by_role("region",name="Jury cases")
        rows=panel.get_by_role("listitem")
        expect(rows).to_have_count(5)
        titles=[row.locator("strong").inner_text() for row in rows.all()]
        for title in titles:
            rows.filter(has_text=title).get_by_role("button",name="Citizen receipt").click()
            expect(page.get_by_role("heading",name="Citizen-reported")).to_be_visible()
            cid=page.url.split("#history/")[1]
            panel.get_by_role("button",name="Staff case").click()
            expect(page).to_have_url(url+"#desk/"+cid)
            expect(page.get_by_label("Linked citizen case")).to_have_value(cid)
            expect(page.get_by_role("button",name="Save incident action")).to_be_visible()
            panel.get_by_role("button",name="Citizen receipt").click()
            expect(page).to_have_url(url+"#history/"+cid)
            expect(page.get_by_role("heading",name="Citizen-reported")).to_be_visible()
            panel.get_by_role("link",name="All five cases").click()
        panel.get_by_role("link",name="Citizen rankings").click()
        expect(page.locator(".recognition-podium article").first).to_be_visible()
        page.goto(url+"#home")
        panel.get_by_role("link",name="Department performance").click()
        expect(page.locator(".rank-unit").first).to_be_visible()
        page.goto(url+"#overview")
        page.get_by_role("button",name="Open demo staff dashboard").click()
        expect(rows).to_have_count(5)
        panel.get_by_role("link",name="Department performance").click()
        expect(page).to_have_url(url+"#performance")
        expect(page.locator(".rank-unit").first).to_be_visible()
        browser.close()
        print("PASS: five matching citizen and assigned staff cases, both dashboards and populated rankings.")

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--port",type=int,default=5176)
    parser.add_argument("--browser",action="store_true")
    args=parser.parse_args()
    check(args.port)
    if args.browser:check_browser(args.port)
