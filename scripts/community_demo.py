"""One isolated, persistent synthetic workspace for the three-device presentation."""
import argparse
from contextlib import closing
import ipaddress
import json
import os
from pathlib import Path
import secrets
import sqlite3
import uvicorn

AREA="municipal_corporation-249234"

def run(args):
    from server.datasets import ROOT,seed,load_files
    root=args.workspace.resolve()
    if os.getenv("RAILWAY_ENVIRONMENT_ID") or os.getenv("RAILWAY_PROJECT_ID"):
        raise SystemExit("Use a dedicated demo host.")
    if not (ROOT/"dist/index.html").is_file():raise SystemExit("Build the frontend first.")
    if not ipaddress.ip_address(args.host).is_loopback and not (args.tls_cert and args.tls_key):
        raise SystemExit("A network listener needs a certificate and key trusted by all three devices.")
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    marker=root/"community-demo-v1"
    if not marker.exists():
        if any(root.iterdir()):raise SystemExit("Choose an empty, private demo workspace.")
        marker.write_text("TRIVENI synthetic local activity",encoding="ascii")
    if marker.read_text(encoding="ascii")!="TRIVENI synthetic local activity":raise SystemExit("Invalid workspace marker.")
    path=root/"community.sqlite3"
    with closing(sqlite3.connect(root/"presenter.lock",timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        for k in tuple(os.environ):
            if k.startswith(("TRIVENI_","TWILIO_","AGORA_","ANTHROPIC_","OPENAI_","WHATSAPP_")):
                os.environ.pop(k)
        accounts=root/"presenter-accounts.json"
        if not accounts.exists():
            with accounts.open("x",encoding="utf8") as f:
                json.dump({k:secrets.token_urlsafe(32) for k in ("citizen_a","citizen_b","roads_officer","administrator")},f,indent=2)
        creds=json.loads(accounts.read_text(encoding="utf8"))
        if getattr(args,"release",False):
            variables=json.loads((root/"railway-private.json").read_text(encoding="utf8"))
            for name in ("TRIVENI_WEB_PUSH_ENABLED","TRIVENI_VAPID_PUBLIC_KEY","TRIVENI_VAPID_PRIVATE_KEY","TRIVENI_VAPID_SUBJECT"):
                os.environ[name]=variables[name]
            if args.offline_model:
                os.environ.update(TRIVENI_VISION_ENABLED="1",TRIVENI_VISION_PROVIDER="blip_local",TRIVENI_BLIP_MODEL_PATH=str(args.offline_model),
                                  TRIVENI_BLIP_CONFIG_PATH=str(args.offline_config or args.offline_model),HF_HUB_OFFLINE="1")
            if args.commit:os.environ["TRIVENI_RELEASE_COMMIT"]=args.commit
        os.environ.update(TRIVENI_SERVE_WEB="1",TRIVENI_DATA_DB=str(path),TRIVENI_REVIEWER_TOKEN=creds["administrator"],
            TRIVENI_DESK_ACCOUNTS=json.dumps({"roads_officer":{"token":creds["roads_officer"],"department":"TRV-roads","location_ids":[AREA]}}))
        from server import accounts as users,cases
        baseline=root/"baseline.sqlite3"
        if not baseline.exists():
            seed(path,load_files());cases.initialize()
            for alias in ("citizen_a","citizen_b"):
                with cases.connection() as db:
                    exists=db.execute("SELECT 1 FROM citizen_accounts WHERE alias=?",(alias,)).fetchone()
                if not exists:users.register(users.Credentials(alias=alias,password=creds[alias]))
                with cases.connection(True) as db:db.execute("INSERT OR REPLACE INTO local_preferences VALUES(?,?,1)",(alias,AREA))
            with closing(sqlite3.connect(path)) as source,closing(sqlite3.connect(root/"baseline.pending")) as dest:source.backup(dest)
            (root/"baseline.pending").replace(baseline)
        elif args.reset or not path.exists():
            with closing(sqlite3.connect(baseline)) as source,closing(sqlite3.connect(path)) as dest:source.backup(dest)
        print("Private presenter credentials:",accounts,flush=True)
        print("Synthetic locality: Lucknow Municipal Corporation. Open /#report/photo, /#community and /#desk.",flush=True)
        uvicorn.run("server.main:app",host=args.host,port=args.port,ssl_certfile=args.tls_cert,ssl_keyfile=args.tls_key,access_log=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=5190)
    parser.add_argument("--tls-cert")
    parser.add_argument("--tls-key")
    parser.add_argument("--release",action="store_true",help="Use the private release Web Push settings in this workspace.")
    parser.add_argument("--offline-model",type=Path)
    parser.add_argument("--offline-config",type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--reset",action="store_true",help="Restore only this marked demo workspace from its baseline.")
    run(parser.parse_args())
