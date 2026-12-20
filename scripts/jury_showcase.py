"""Run the real application on loopback with a new, isolated fictional recording database."""
import argparse
import asyncio
from contextlib import closing, ExitStack
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import tempfile

def render_voice(text,language):
    from fastapi import HTTPException
    import sys
    try:
        result=subprocess.run([sys.executable,"-m","scripts.jury_voice"],input=json.dumps({"text":text,"language":language}).encode(),
                              capture_output=True,timeout=12,check=True)
        if result.stdout[:4]!=b"RIFF":raise ValueError("Invalid recording")
        return result.stdout
    except (OSError,ValueError,subprocess.SubprocessError):
        raise HTTPException(503,"Offline voice unavailable. Read the transcript.")

def installed_voices():
    from fastapi import HTTPException
    voices={}
    for lang,phrase in (("en","Voice check."),("hi","आवाज़ की जाँच।")):
        try:voices[lang]=bool(render_voice(phrase,lang))
        except HTTPException:pass
    return voices

def run(port, workspace=None, seed_only=False, ready_file=None):
    import uvicorn
    from fastapi import FastAPI, Request, HTTPException
    from starlette.responses import Response
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    if os.getenv("RAILWAY_ENVIRONMENT_ID") or os.getenv("RAILWAY_PROJECT_ID"):
        raise SystemExit("The jury launcher is restricted to local fictional workspaces.")
    if seed_only and not workspace:
        raise SystemExit("--seed-only requires --workspace.")
    with ExitStack() as stack:
        scratch=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="triveni-fictional-")))
        root=scratch
        if workspace:
            root=Path(workspace).expanduser().resolve()
            marker=root/"triveni-jury-v1"
            if root.exists() and any(root.iterdir()) and not (marker.is_file() and marker.read_text()=="fictional"):
                raise SystemExit("Choose a new or previously initialized jury workspace.")
            if os.getenv("TRIVENI_DATA_DB") and Path(os.environ["TRIVENI_DATA_DB"]).resolve().is_relative_to(root):
                raise SystemExit("Choose a workspace separate from the configured application database.")
            root.mkdir(parents=True,exist_ok=True,mode=0o700)
            if not marker.exists():marker.write_text("fictional")
            lock=stack.enter_context(closing(sqlite3.connect(root/"workspace.lock",timeout=0)))
            try:lock.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError:raise SystemExit("This jury workspace is already open.")

        path=Path(root)/"recording.sqlite3";baseline=Path(root)/"baseline.sqlite3"
        # Never inherit live accounts, webhooks, recipients or AI provider credentials.
        for k in tuple(os.environ):
            if k.startswith(("TRIVENI_","AGORA_","OPENAI_","ANTHROPIC_","TWILIO_","WHATSAPP_")):os.environ.pop(k)
        for k in ("PUBLIC_BASE_URL","META_APP_SECRET"):os.environ.pop(k,None)
        seed_path=scratch/"new-seed.sqlite3"
        if baseline.exists():
            with closing(sqlite3.connect(baseline)) as stored:
                password,secret,scene_json=stored.execute("SELECT password,secret,scenes FROM local_jury_seed").fetchone()
            scenes=json.loads(scene_json)
        else:password,secret=secrets.token_urlsafe(36),secrets.token_hex(32)
        from server.showcase_cases import SCENES, seed_five
        officer,reviewer,water=[secrets.token_urlsafe(36) for _ in range(3)]
        desk_accounts={"exercise_water":{"token":water,"department":"TRV-water-rural"},
                      "exercise_medical":{"token":secrets.token_urlsafe(36),"department":"TRV-health"},
                      "water_reviewer":{"token":secrets.token_urlsafe(36),"department":"TRV-water-urban",
                                        "role":"department_supervisor","location_ids":["municipal_corporation-249234"]}}
        for slug,_,_,_,_,department,*_ in SCENES:
            desk_accounts["featured_"+slug]={"token":secrets.token_urlsafe(36),"department":department}
        os.environ.update(TRIVENI_DATA_DB=str(path if baseline.exists() else seed_path),TRIVENI_SERVE_WEB="1",TRIVENI_DEMO_MODE="1",
            TRIVENI_DEMO_SECRET=secret,TRIVENI_OFFICER_TOKEN=officer,TRIVENI_REVIEWER_TOKEN=reviewer,
            TRIVENI_DESK_ACCOUNTS=json.dumps(desk_accounts))
        import time
        directory=Path(root)/"exercise-facilities.json"
        desks={"police":"TRV-police","hospital":"TRV-health","fire":"TRV-fire","water":"TRV-water-urban",
               "power":"TRV-power","road":"TRV-roads","sanitation":"TRV-sanitation","municipal":"TRV-municipal"}
        facilities=[dict(name="Exercise "+k+" desk",kind=k,department_id=desk,public_listing=True,demonstration=True,lat=26.848+i*.0019,
            lon=80.946+i*.0023,accuracy_m=100,source="https://example.invalid/fictional-directory",
            location_id="municipal_corporation-249234",verified_until=int(time.time())+365*86400)
            for i,(k,desk) in enumerate(desks.items())]
        facilities.append(dict(name="Harpalpur water office",kind="water",department_id="TRV-water-rural",
                               location_id="village-165576",lat=26.6208,lon=81.3502,accuracy_m=100,
                               public_listing=True,demonstration=True,source="https://example.invalid/fictional-directory",
                               verified_until=int(time.time())+365*86400))
        directory.write_text(json.dumps(facilities),encoding="utf8")
        os.environ["TRIVENI_RESOURCE_DIRECTORY"]=str(directory)
        from server.main import app as real_app, lifespan
        from server import accounts, cases
        from server.showcase_fixture import populate
        def copy_db(source,target):
            with closing(sqlite3.connect(source)) as src,closing(sqlite3.connect(target)) as dst:src.backup(dst)
        def update_snapshot(target):
            with closing(sqlite3.connect(target)) as stored:
                saved=json.loads(stored.execute("SELECT scenes FROM local_jury_seed").fetchone()[0])
            if {s["slug"] for s in saved.get("featured",[])}=={s[0] for s in SCENES}:
                return saved
            # Upgrade a copy so an interrupted first run leaves both cases and receipts intact.
            staged=scratch/(target.stem+"-upgrade.sqlite3")
            copy_db(target,staged)
            os.environ["TRIVENI_DATA_DB"]=str(staged)
            cases.initialize()
            session=accounts.login(accounts.Credentials(alias="jury_reporter_0",password=password))
            saved["featured"]=asyncio.run(seed_five("Bearer "+session["token"],"Bearer "+reviewer))
            with closing(sqlite3.connect(staged)) as db,db:
                db.execute("UPDATE local_jury_seed SET scenes=?",(json.dumps(saved),))
            copy_db(staged,target)
            return saved
        if not baseline.exists():
            scenes=asyncio.run(populate(password))
            with closing(sqlite3.connect(seed_path)) as seeded:
                seeded.execute("CREATE TABLE local_jury_seed(password TEXT,secret TEXT,scenes TEXT)")
                seeded.execute("INSERT INTO local_jury_seed VALUES(?,?,?)",(password,secret,json.dumps(scenes)))
                seeded.commit()
            copy_db(seed_path,root/"baseline.pending")
            os.replace(root/"baseline.pending",baseline)
        else:
            scenes=update_snapshot(baseline)
            if path.exists():update_snapshot(path)
        if not path.exists():
            copy_db(baseline,root/"recording.pending")
            os.replace(root/"recording.pending",path)
        os.environ["TRIVENI_DATA_DB"]=str(path)
        if seed_only:
            print(f"Ready: {len(scenes['featured'])} featured incidents in the isolated workspace.",flush=True)
            return
        real_app.state.jury_workspace=True
        real_app.state.local_voices=installed_voices()
        real_app.state.render_voice=render_voice
        app=FastAPI(lifespan=lambda _:lifespan(real_app),docs_url=None,openapi_url=None,redoc_url=None)
        app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1"])
        gate=asyncio.Lock()
        @app.middleware("http")
        async def serialize(request:Request,call_next):
            if not request.url.path.startswith("/api/"):return await call_next(request)
            if request.method=="GET" and request.url.path.startswith("/api/live/"):
                return await call_next(request)
            if request.method=="POST" and (request.headers.get("sec-fetch-site")=="cross-site" or
                request.headers.get("origin") not in {None,f"http://localhost:{bound}",f"http://127.0.0.1:{bound}"}):
                return Response(status_code=403)
            async with gate:
                response=await call_next(request)
                response.headers["Cache-Control"]="no-store"
                return response
        @app.post("/api/showcase/enter/{role}")
        def enter(role:str):
            if role=="citizen":
                result=accounts.login(accounts.Credentials(alias="jury_reporter_0",password=password))
                return {"token":result["token"],**scenes}
            if role in {"water","supervisor"}:return cases.login("Bearer "+(water if role=="water" else reviewer))
            if role=="officer":return cases.login("Bearer "+officer)
            if role=="water-reviewer":return cases.login("Bearer "+desk_accounts["water_reviewer"]["token"])
            if role=="medical":return cases.login("Bearer "+desk_accounts["exercise_medical"]["token"])
            if role.startswith("case-"):
                scene=next((s for s in scenes["featured"] if "case-"+s["slug"]==role),None)
                if scene:
                    cid="TC-"+scene["request_id"].replace("-","")
                    decision=cases.get_case(cid,scene["token"])["current"] or {}
                    assigned=next((a for a in desk_accounts.values() if a["department"]==decision.get("suggested_department")
                                   and a.get("role","department_officer")=="department_officer"),None)
                    if assigned:return cases.login("Bearer "+assigned["token"])
                    raise HTTPException(409,"Open the exercise supervisor to review this case's current assignment.")
            raise HTTPException(404)
        @app.post("/api/showcase/reset")
        def reset():
            copy_db(baseline,path)
            cases.initialize()
            return {"reset":True}
        app.mount("/",real_app)
        config=uvicorn.Config(app,host="127.0.0.1",port=port,access_log=False)
        with config.bind_socket() as sock:
            bound=sock.getsockname()[1]
            if ready_file:
                dest=Path(ready_file)
                staged=dest.with_suffix(".pending")
                staged.write_text(str(bound))
                os.replace(staged,dest)
            print(f"Five jury cases ready at http://localhost:{bound}/#home",flush=True)
            uvicorn.Server(config).run(sockets=[sock])
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=5174)
    parser.add_argument("--workspace",help="Dedicated local directory for the fictional jury database")
    parser.add_argument("--ready-file",help=argparse.SUPPRESS)
    parser.add_argument("--seed-only",action="store_true")
    args=parser.parse_args()
    run(args.port,args.workspace,args.seed_only,args.ready_file)

