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
from types import SimpleNamespace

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
    gateway=os.getenv("TRIVENI_INTERNAL_GATEWAY","")
    hosted=bool(getattr(args,"ready_file",None))
    pin=os.getenv("TRIVENI_PRESENTATION_PIN","")
    if hosted and (args.reset or args.host!="127.0.0.1" or len(gateway)<32 or not (pin.isascii() and pin.isdecimal() and len(pin)==5)):
        raise SystemExit("Protected presenter configuration is incomplete.")
    model_key=os.getenv("TRIVENI_PRESENTATION_MODEL_KEY")
    model_name=os.getenv("TRIVENI_PRESENTATION_MODEL") or "gpt-4o-mini"
    presenter_accounts=os.getenv("TRIVENI_PRESENTATION_ACCOUNTS")
    citizen_codes=json.loads(os.getenv("TRIVENI_PRESENTATION_CITIZEN_CODES") or "{}")
    if hosted:
        args.offline_model=os.getenv("TRIVENI_PRESENTATION_LOCAL_MODEL")
        args.offline_config=os.getenv("TRIVENI_PRESENTATION_LOCAL_CONFIG")
    with closing(sqlite3.connect(root/"presenter.lock",timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        for k in tuple(os.environ):
            if k.startswith(("TRIVENI_","TWILIO_","AGORA_","ANTHROPIC_","OPENAI_","WHATSAPP_")):
                os.environ.pop(k)
        accounts=root/"presenter-accounts.json"
        if hosted:
            from scripts.prepare_up_rise import prepare,save_new
            if presenter_accounts:
                values=json.loads(presenter_accounts)
                names={"citizen_a","citizen_b","roads_officer","administrator"}
                if not isinstance(values,dict) or set(values)!=names or not all(isinstance(s,str) and len(s)>=32 for s in values.values()) or len(set(values.values()))!=4:
                    raise SystemExit("Invalid private presenter account configuration.")
                save_new(accounts,values)
                if json.loads(accounts.read_text(encoding="utf8"))!=values:raise SystemExit("Existing presenter credentials differ.")
            prepare(root)
        if not accounts.exists():
            with accounts.open("x",encoding="utf8") as f:
                json.dump({k:secrets.token_urlsafe(32) for k in ("citizen_a","citizen_b","roads_officer","administrator")},f,indent=2)
        creds=json.loads(accounts.read_text(encoding="utf8"))
        if hosted:
            central_file=root/"central-intake.json"
            save_new(central_file,{"token":secrets.token_urlsafe(40)})
            central=json.loads(central_file.read_text(encoding="utf8"))["token"]
            os.environ.update(TRIVENI_OFFICER_TOKEN=central,TRIVENI_CENTRAL_INTAKE="1")
            if citizen_codes and (set(citizen_codes)!={"citizen_a","citizen_b"} or
                    not all(isinstance(c,str) and 4<=len(c)<=12 for c in citizen_codes.values()) or len(set(citizen_codes.values())|{pin})!=3):
                raise SystemExit("Configure distinct presentation citizen codes.")
        if getattr(args,"release",False):
            variables=json.loads((root/"railway-private.json").read_text(encoding="utf8"))
            for name in ("TRIVENI_WEB_PUSH_ENABLED","TRIVENI_VAPID_PUBLIC_KEY","TRIVENI_VAPID_PRIVATE_KEY","TRIVENI_VAPID_SUBJECT"):
                os.environ[name]=variables[name]
            if args.offline_model:
                os.environ.update(TRIVENI_VISION_ENABLED="1",TRIVENI_VISION_PROVIDER="blip_local",TRIVENI_BLIP_MODEL_PATH=str(args.offline_model),
                                  TRIVENI_BLIP_CONFIG_PATH=str(args.offline_config or args.offline_model),HF_HUB_OFFLINE="1")
            if args.commit:os.environ["TRIVENI_RELEASE_COMMIT"]=args.commit
            if hosted and model_key and not args.offline_model:
                os.environ.update(OPENAI_API_KEY=model_key,OPENAI_MODEL=model_name,TRIVENI_VISION_ENABLED="1")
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
        elif hosted and not path.exists():
            raise SystemExit("Presentation database is missing from its initialized volume.")
        elif args.reset or not path.exists():
            with closing(sqlite3.connect(baseline)) as source,closing(sqlite3.connect(path)) as dest:source.backup(dest)
        print("Private presenter credentials:",accounts,flush=True)
        print("Synthetic locality: Lucknow Municipal Corporation. Open /#report/photo, /#community and /#desk.",flush=True)
        if hosted:
            from server.main import app
            app.state.presentation=SimpleNamespace(gateway=gateway,pin=pin,officer=central,
                citizen_codes={alias:(code,creds[alias]) for alias,code in citizen_codes.items()})
            config=uvicorn.Config(app,host=args.host,port=0,access_log=False)
            from server.worker_listener import run as serve_worker
            with config.bind_socket() as sock:
                serve_worker(config,sock,args.ready_file)
        else:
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
    parser.add_argument("--ready-file",type=Path,help=argparse.SUPPRESS)
    parser.add_argument("--reset",action="store_true",help="Restore only this marked demo workspace from its baseline.")
    run(parser.parse_args())
