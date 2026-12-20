"""Check a marked synthetic workspace through its HTTP interface without creating a complaint."""
import argparse
from contextlib import ExitStack
import hashlib
import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from .community_demo import AREA

def check(workspace,origin,expected_commit=None,presentation=False):
    if (workspace/"community-demo-v1").read_text(encoding="ascii")!="TRIVENI synthetic local activity":
        raise ValueError("Expected an isolated presentation workspace.")
    url=urlsplit(origin)
    if url.username or url.password or url.query or url.fragment or url.path.rstrip("/")!=("/presentation" if presentation else ""):
        raise ValueError("Supply the presentation service origin.")
    if url.scheme!="https" and not (url.scheme=="http" and (url.hostname=="localhost" or ipaddress.ip_address(url.hostname).is_loopback)):
        raise ValueError("Remote presentation credentials require HTTPS.")
    creds=json.loads((workspace/"presenter-accounts.json").read_text(encoding="utf8"))
    with httpx.Client(base_url=origin.rstrip("/")+"/api/",timeout=12,follow_redirects=False) as client, ExitStack() as logout:
        if presentation:
            settings=json.loads((workspace/"presentation-private.json").read_text(encoding="utf8"))
            root=client.get(f"{url.scheme}://{url.netloc}/api/release")
            root.raise_for_status()
            if not expected_commit or root.json().get("commit")!=expected_commit:
                raise ValueError("Select the expected deployment before presenter authentication.")
            home=client.get(origin.rstrip("/")+"/",auth=("presenter",settings["TRIVENI_PRESENTATION_ACCESS_TOKEN"]))
            home.raise_for_status()
            if not client.cookies.get("triveni_presenter_access"):raise ValueError("Protected presentation tenant is starting or unavailable.")
        def get(path,headers=None):
            result=client.get(path,headers=headers);result.raise_for_status();return result.json()
        def login(path,body,headers=None):
            result=client.post(path+"/login",json=body,headers=headers)
            result.raise_for_status();h={"Authorization":"Bearer "+result.json()["token"]}
            logout.callback(client.post,path+"/logout",headers=h,json={})
            return h
        if not get("ready")["ready"]:
            raise ValueError("Storage is unavailable.")
        health=get("health")
        if presentation and not health.get("presentation_tenant"):raise ValueError("The selected API is not the protected presentation tenant.")
        release=get("release")
        if release["version"]!="up-rise-1.3" or (expected_commit and release["commit"]!=expected_commit):
            raise ValueError("Unexpected release revision.")
        entry=client.get(origin.rstrip("/")+"/")
        entry.raise_for_status()
        if hashlib.sha256(entry.content).hexdigest()!=release["frontend_sha256"]:
            raise ValueError("Frontend build differs from the API's release.")
        codes_file=workspace/"citizen-demo-codes.json"
        citizen_secrets=json.loads(codes_file.read_text(encoding="utf8")) if presentation and codes_file.exists() else creds
        for name in ("citizen_a","citizen_b"):
            h=login("citizen",{"alias":name,"password":citizen_secrets[name]})
            prefs=get("citizen/local",h)["preferences"]
            if not prefs or not prefs["enabled"] or prefs["locality"]!=AREA:raise ValueError(name+" needs the Lucknow demo subscription.")
            if not get("live/citizen?wait=0",h)["cursor"]:
                raise ValueError("Citizen live cursor is unavailable.")
        h=login("staff",{},{"Authorization":"Bearer "+(settings["TRIVENI_PRESENTATION_PIN"] if presentation else creds["roads_officer"])})
        officer=get("officer/session",h)
        if presentation and officer["profile"]!="central_grievance_officer":raise ValueError("Central intake access unavailable.")
        if not presentation and officer["department"]!="TRV-roads":raise ValueError("Roads officer scope mismatch.")
        if not get("live/staff?wait=0",h)["cursor"]:
            raise ValueError("Officer live cursor is unavailable.")
        admin=login("staff",{},{"Authorization":"Bearer "+creds["administrator"]})
        overview=get("state/database",admin)
        if overview["attachment_storage"].get("media_tables")!=2:
            raise ValueError("Photo or audio storage is unavailable.")
        print(json.dumps({"transport":url.scheme,"release":release,"storage":overview["database"],"schema":overview["schema_version"],
            "authenticated_presenter_accounts":4,"locality":AREA,"foreground_cursors":"available",
            "stored_intake_photos":overview["totals"]["intake_photos"],"text_provider_configured":health["llm_configured"],
            "attachment_storage":overview["attachment_storage"],"integrations":overview["configuration"],
            "device_permission":"Check on both phones under Local civic activity."},indent=2))

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--workspace",type=Path,required=True);args.add_argument("--origin",required=True)
    args.add_argument("--commit",help="Require this exact source commit before sending presenter credentials.")
    args.add_argument("--presentation",action="store_true")
    values=args.parse_args();check(values.workspace,values.origin,values.commit,values.presentation)
