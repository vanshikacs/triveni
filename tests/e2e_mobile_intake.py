"""Freshly registered citizens report across departments to a continuously open central desk."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from e2e_phase2 import register_report
from e2e_presentation import service,wait_notification

LIVE="https://triveni-production.up.railway.app"
AREA="municipal_corporation-249234"

def register_citizen(page,url,alias):
    page.goto(url+"/#profile")
    page.get_by_role("radio",name="Create a new account").check()
    page.get_by_label("Account alias").fill(alias)
    page.get_by_label("Passphrase or demo PIN",exact=True).fill(str(1000+secrets.randbelow(9000)))
    page.get_by_role("button",name="Create account",exact=True).click()
    expect(page.get_by_text("Signed in as",exact=False).filter(has_text=alias)).to_be_visible()
    page.get_by_role("button",name="I saved the code").click()
    page.get_by_role("link",name="Choose your locality and enable device notifications").click()
    page.get_by_label("Locality for updates").select_option(AREA)
    page.get_by_role("button",name="Receive local updates").click()
    expect(page.get_by_text("Subscribed locality",exact=False)).to_be_visible()

def run(revision=None, private=None, output=None, web_push=False):
    result={"physical_devices":0,"reports":[]}
    def save():
        if output:output.write_text(json.dumps(result,indent=2),encoding="utf8")
    with TemporaryDirectory() as tmp,ExitStack() as stack:
        root=Path(tmp)
        if revision:
            origin=LIVE
            settings=json.loads((private/"presentation-private.json").read_text())
            gate,pin=settings["TRIVENI_PRESENTATION_ACCESS_TOKEN"],settings["TRIVENI_PRESENTATION_PIN"]
            assert output and not output.exists(),"Use a distinct evidence file for an intentional new run."
        else:
            gate,pin=secrets.token_urlsafe(40),"47293"
            origin=stack.enter_context(service(root,gate,pin))
        url=origin+"/presentation"
        pw=stack.enter_context(sync_playwright())
        def device(name,width):
            ctx=pw.chromium.launch_persistent_context(root/name,channel="chrome",
                viewport={"width":width,"height":800},http_credentials={"origin":origin,"username":"presenter","password":gate},
                permissions=["notifications"] if web_push else [],ignore_default_args=["--disable-background-networking"] if web_push else [])
            stack.callback(ctx.close)
            return ctx,ctx.pages[0]
        a_ctx,a=device("a",360)
        _,b=device("b",390)
        _,desk=device("staff",1440)
        release=a.request.get(origin+"/api/release").json()
        if revision:assert release["commit"]==revision
        a.goto(url+"/")
        assert a.request.get(url+"/api/health").json()["presentation_tenant"]
        suffix=secrets.token_hex(4)
        aliases=["field_a_"+suffix,"field_b_"+suffix]
        result.update(origin=url,release=release,registered_accounts=aliases)
        for page,alias in zip((a,b),aliases):
            register_citizen(page,url,alias)
        if web_push:
            for page in (a,b):
                page.goto(url+"/#community")
                page.get_by_role("button",name="Enable device notifications").click()
                expect(page.get_by_role("button",name="Disable device notifications")).to_be_visible(timeout=65000)
        assert any(c["name"]=="triveni_citizen_device" and c["httpOnly"] and c["path"]=="/presentation/api/citizen" and
            (not revision or c["secure"]) for c in a_ctx.cookies())
        b.goto(url+"/#community")
        desk.goto(url+"/#desk")
        desk.get_by_label("Demo officer PIN or staff token").fill(pin)
        desk.get_by_role("button",name="Open workspace").click()
        expect(desk.get_by_role("heading",name="Central grievance intake")).to_be_visible(timeout=30000)
        token=desk.evaluate("JSON.parse(sessionStorage.getItem('triveni-presentation:triveni-staff-session')).token")
        headers={"Authorization":"Bearer "+token}
        account_dir=private if revision else root/"operational.sqlite3.up-rise"
        admin={"Authorization":"Bearer "+json.loads((account_dir/"presenter-accounts.json").read_text(encoding="utf8"))["administrator"]}
        assert desk.request.get(url+"/api/state/database",headers=headers).status==403
        assert desk.request.get(origin+"/api/officer/session",headers=headers).status==403
        for category,description,invite in (
            ("road","UP RISE field rehearsal: a pothole has damaged the road surface.",True),
            ("water","The pipe is broken.",True),
            ("sanitation","UP RISE field rehearsal: garbage is overflowing from a public bin.",True),
            ("power","Electricity supply is interrupted in the locality.",True),
            ("review","Something needs attention.",False)):
            if category=="water":
                a_ctx.close()
                a_ctx,a=device("a",360)
                a.goto(url+"/#profile")
                expect(a.get_by_role("button",name="Sign out and clear tab receipts")).to_be_visible(timeout=30000)
                expect(a.get_by_text("Signed in as",exact=False).filter(has_text=aliases[0])).to_be_visible()
                assert any(c["name"]=="triveni_citizen_device" for c in a_ctx.cookies())
                a_ctx.set_offline(True)
                a.locator('a[href="#history"]').first.evaluate("el=>el.click()")
                a_ctx.set_offline(False)
                result["citizen_survived_browser_restart"]=True
            second_reporter=category in {"sanitation","power"}
            reporter,observer=(b,a) if second_reporter else (a,b)
            observer.goto(url+"/#community")
            reporter.goto(url+"/#home")
            reporter.locator(".citizen-hero").get_by_role("link",name="Report an Issue").click()
            expect(reporter.get_by_text("Open camera",exact=True)).to_be_in_viewport()
            expect(reporter.get_by_text("Upload photo",exact=True)).to_be_in_viewport()
            reporter.locator("#complaint").fill(description)
            if invite:
                reporter.locator("#lgd-location").select_option(AREA)
                reporter.get_by_label("Invite local observations").check()
            media=category in {"road","sanitation"}
            if media:
                photo=Path(os.environ["TEMP"])/"triveni-up-rise-public-photos"/(category+".jpg") if revision else Path("data/jury-road-sample.jpg")
                reporter.get_by_label("Upload photo",exact=True).set_input_files(photo)
            endpoint=url+"/api/cases"+("/with-media" if media else "")
            with reporter.expect_response(lambda r:r.url==endpoint and r.request.method=="POST",timeout=45000) as saved:
                if media:reporter.get_by_role("button",name="Submit photo report now").click()
                else:register_report(reporter)
            assert saved.value.ok
            cid=saved.value.json()["id"]
            assert cid not in [r["id"] for r in result["reports"]]
            record={"input":category,"id":cid,"reporter":aliases[int(second_reporter)]}
            result["reports"].append(record);save()
            expect(desk.locator('.queue-card[data-receipt="'+cid+'"]')).to_be_visible(timeout=45000)
            desk.get_by_role("button",name="Notifications",exact=True).click()
            desk.locator('dialog[open] a[href="#desk/'+cid+'"]').first.click()
            expect(desk.get_by_text(description,exact=True).first).to_be_visible(timeout=40000)
            record["staff_notice"]=True
            if media:
                original=desk.request.get(url+"/api/officer/cases/"+cid+"/local/original",headers=headers)
                assert original.ok and original.body()==photo.read_bytes()
                record["original_photo_verified"]=True
            if invite:
                case=desk.request.get(url+"/api/officer/cases/"+cid+"/local",headers=headers).json()
                li=case["issue"]["id"]
                notice=observer.locator('a[href="#community/'+li+'"]').filter(has_text="Help verify")
                expect(notice).to_be_visible(timeout=45000)
                if web_push:
                    wait_notification(observer,"community/"+li)
                    record["locality_desktop_push"]=True
                notice.click()
                observer.get_by_label("I can provide additional information").check()
                note="Presentation check of the "+category+" report."
                observer.get_by_label("Comment for the officer").fill(note)
                observer.get_by_role("button",name="Save observation").click()
                expect(desk.get_by_text(note,exact=True)).to_be_visible(timeout=45000)
                record.update(local_issue=li,community_contribution=True)
            if category in {"road","water","sanitation"}:
                reporter.get_by_role("link",name="My complaints · Timeline and feedback").click()
                decision="Central intake accepted the "+category+" rehearsal report."
                desk.get_by_label("Incident action").select_option("accept")
                desk.get_by_label("Action note").fill(decision)
                desk.get_by_role("button",name="Save incident action").click()
                expect(reporter.get_by_text(decision,exact=True)).to_be_visible(timeout=45000)
                record["citizen_received_acceptance"]=True
                if web_push:
                    wait_notification(reporter,"history/"+cid)
                    record["acceptance_desktop_push"]=True
            stored=desk.request.get(url+"/api/cases/"+cid+"/timeline",headers=headers).json()
            record.update(category=(stored["case"]["current"] or {}).get("category"),department=(stored["case"]["current"] or {}).get("suggested_department"))
            if category=="water":assert record["department"]=="TRV-water-urban"
            trace=desk.request.get(url+"/api/state/database/receipt",params={"case_id":cid},headers=admin).json()
            work=next(item for item in trace["items"] if item["id"]==cid)
            actions={event["action"] for event in trace["history"]}
            assert trace["id"]==cid and trace["citizen"] and work["incident_id"] and "received" in actions
            assert trace["assessment"]["category"]==("other" if category=="review" else category)
            if category=="review":assert work["department"] is None
            if invite:assert trace["community"] and trace["local_notices"]
            if record.get("citizen_received_acceptance"):assert "assignment_accepted" in actions
            record.update(incident=work["incident_id"],stored_status=work["work_status"],
                          notice_events=len(trace["local_notices"]),owner=trace["citizen"])
            save()
        desk.reload()
        for record in result["reports"]:
            expect(desk.locator('.queue-card[data-receipt="'+record["id"]+'"]')).to_be_visible(timeout=30000)
        assert len({record["owner"] for record in result["reports"]})==2
        result["all_five_after_refresh"]=True;save()
        for page in (a,b):
            page.goto(url+"/#community")
            if web_push:
                page.get_by_role("button",name="Disable device notifications").click()
                expect(page.get_by_role("button",name="Enable device notifications")).to_be_visible(timeout=35000)
            page.get_by_role("button",name="Pause updates").click()
            expect(page.get_by_text("Local updates paused",exact=True)).to_be_visible()
        print(json.dumps(result))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live-commit")
    parser.add_argument("--private",type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--web-push",action="store_true")
    args=parser.parse_args()
    run(args.live_commit,args.private,args.output,args.web_push)
