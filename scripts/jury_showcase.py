"""Run the real application on loopback with a new, isolated fictional recording database."""
import argparse
import asyncio
from contextlib import closing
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

def run(port):
    import uvicorn
    from fastapi import FastAPI, Request, HTTPException
    from starlette.responses import Response
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    with tempfile.TemporaryDirectory(prefix="triveni-fictional-") as root:
        path=Path(root)/"recording.sqlite3";baseline=Path(root)/"baseline.sqlite3"
        # Never inherit live accounts, webhooks, recipients or AI provider credentials.
        for k in tuple(os.environ):
            if k.startswith(("TRIVENI_","AGORA_","OPENAI_","ANTHROPIC_","TWILIO_","WHATSAPP_")):os.environ.pop(k)
        officer,reviewer,password,water=[secrets.token_urlsafe(36) for _ in range(4)]
        os.environ.update(TRIVENI_DATA_DB=str(path),TRIVENI_SERVE_WEB="1",TRIVENI_DEMO_MODE="1",
            TRIVENI_DEMO_SECRET=secrets.token_hex(32),TRIVENI_OFFICER_TOKEN=officer,TRIVENI_REVIEWER_TOKEN=reviewer,
            TRIVENI_DESK_ACCOUNTS=json.dumps({"exercise_water":{"token":water,"department":"TRV-water-rural"}}))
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
        scenes=asyncio.run(populate(password))
        def copy_db(source,target):
            with closing(sqlite3.connect(source)) as src,closing(sqlite3.connect(target)) as dst:src.backup(dst)
        copy_db(path,baseline)
        real_app.state.jury_workspace=True
        real_app.state.local_voices=installed_voices()
        real_app.state.render_voice=render_voice
        app=FastAPI(lifespan=lambda _:lifespan(real_app),docs_url=None,openapi_url=None,redoc_url=None)
        app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1"])
        gate=asyncio.Lock()
        @app.middleware("http")
        async def serialize(request:Request,call_next):
            if not request.url.path.startswith("/api/"):return await call_next(request)
            if request.method=="POST" and (request.headers.get("sec-fetch-site")=="cross-site" or
                request.headers.get("origin") not in {None,f"http://localhost:{port}",f"http://127.0.0.1:{port}"}):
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
            raise HTTPException(404)
        @app.post("/api/showcase/reset")
        def reset():
            copy_db(baseline,path)
            return {"reset":True}
        app.mount("/",real_app)
        print(f"Fictional recording workspace ready at http://localhost:{port}/#samman",flush=True)
        uvicorn.run(app,host="127.0.0.1",port=port,access_log=False)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=5174)
    run(parser.parse_args().port)

