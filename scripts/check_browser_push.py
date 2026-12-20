"""Try real browser push on disposable accounts. No handsets or simulated push events."""
from contextlib import ExitStack
import base64
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright
from .community_demo import AREA
from .prepare_up_rise import prepare


def register_browser(stack, browser, profile, origin, key, token):
    ctx=browser.launch_persistent_context(profile,channel="chrome",permissions=["notifications"],
                                          ignore_default_args=["--disable-background-networking"])
    stack.callback(ctx.close)
    page=ctx.pages[0]
    page.goto(origin)
    # Browser obtains its own device keys and push-service endpoint. Neither enters the test log.
    result=page.evaluate("""async ({key,token})=>Promise.race([(async()=>{
        const reg=await navigator.serviceWorker.ready;
        const bytes=Uint8Array.from(atob(key.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
        const sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:bytes});
        const {endpoint,keys}=sub.toJSON();
        const response=await fetch('/api/citizen/local/push',{method:'POST',
            headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},
            body:JSON.stringify({endpoint,keys,receipt_updates:true})});
        return response.ok?'registered':'HTTP '+response.status;
    })().catch(e=>e.name+': '+e.message),new Promise(r=>setTimeout(()=>r('Subscription timeout'),45000))])""",
                         {"key":key,"token":token})
    if result!="registered":
        raise RuntimeError("Chrome device registration: "+result)
    return page


def wait_notice(page, target):
    page.wait_for_function("""async target=>(await (await navigator.serviceWorker.ready).getNotifications())
        .some(n=>n.data?.route===target)""",arg=target,timeout=60000)


def run(root):
    workspace=root/"presenter"
    creds=prepare(workspace)
    with socket.socket() as slot:
        slot.bind(("127.0.0.1",0))
        port=slot.getsockname()[1]
    origin=f"http://127.0.0.1:{port}"
    with ExitStack() as stack:
        proc=subprocess.Popen([sys.executable,"-m","scripts.community_demo","--workspace",str(workspace),
                               "--release","--port",str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def stop():
            proc.terminate()
            proc.wait(15)
        stack.callback(stop)
        api=stack.enter_context(httpx.Client(base_url=origin+"/api/",timeout=12))
        for _ in range(100):
            try:
                if api.get("ready").is_success:break
            except httpx.ConnectError:pass
            time.sleep(.15)
        pw=stack.enter_context(sync_playwright())
        def post(path,body,headers):
            r=api.post(path,json=body,headers=headers)
            r.raise_for_status()
            return r.json()
        participants={}
        for alias in ("citizen_b","citizen_a"):
            token=post("citizen/login",{"alias":alias,"password":creds[alias]}, {})["token"]
            h={"Authorization":"Bearer "+token}
            key=api.get("citizen/local",headers=h).raise_for_status().json()["push_key"]
            page=register_browser(stack,pw.chromium,root/alias,origin,key,token)
            participants[alias]=(h,page)
        a,phone_a=participants["citizen_a"]
        b,phone_b=participants["citizen_b"]
        sample=Path(__file__).resolve().parents[1]/"data"/"jury-road-sample.jpg"
        body={"request_id":str(uuid4()),"text":"Rehearsal report: a pothole in the road.", "location_id":AREA,
              "share_local_issue":True,"photo":base64.b64encode(sample.read_bytes()).decode("ascii")}
        cid=post("cases/with-media",body,{**a,"X-Case-Token":secrets.token_urlsafe(32)})["id"]
        feed=api.get("citizen/local",headers=b).raise_for_status().json()["items"]
        wait_notice(phone_b,"community/"+feed[0]["issue"])
        officer=post("staff/login",{},{"Authorization":"Bearer "+creds["roads_officer"]})["token"]
        post("officer/cases/"+cid+"/action",{"revision":0,"action":"accept","note":"Accepted for rehearsal inspection."},
             {"Authorization":"Bearer "+officer})
        wait_notice(phone_a,"history/"+cid)
        print("Browser notification records observed for the locality issue and private acceptance on separate desktop profiles.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))
