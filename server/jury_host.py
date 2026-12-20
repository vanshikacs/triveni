"""A password-protected mount for the existing fictional launcher in the same deployment."""
import asyncio
import hashlib
import hmac
import os
import secrets
import subprocess
import sys
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic
from fastapi.staticfiles import StaticFiles
from .datasets import ROOT, database_path

PREFIX="/jury-workspace"
router=APIRouter(prefix=PREFIX)
basic=HTTPBasic(auto_error=False)

def enabled():
    return len(os.getenv("TRIVENI_JURY_ACCESS_TOKEN",""))>=32

def workspace_path():
    db=database_path().resolve()
    return db.with_name(db.name+".jury-workspace-v2")

@asynccontextmanager
async def lifespan(app):
    if not enabled():
        yield
        return
    with tempfile.TemporaryDirectory(prefix="triveni-jury-listener-") as tmp:
        ready=Path(tmp)/"port"
        # The worker receives no production secrets, recipient lists or database path.
        env={k:v for k,v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL","VIRTUAL_ENV"}}
        proc=subprocess.Popen([sys.executable,"-m","scripts.jury_showcase","--workspace",str(workspace_path()),
                               "--port","0","--ready-file",str(ready)],cwd=ROOT,env=env,stdin=subprocess.DEVNULL)
        app.state.jury_listener=(proc,ready)
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=35) as client:
                app.state.jury_client=client
                yield
        finally:
            if proc.poll() is None:proc.terminate()
            try:await asyncio.to_thread(proc.wait,10)
            except subprocess.TimeoutExpired:
                proc.kill()
                await asyncio.to_thread(proc.wait)

def signature(key,expiry):
    return hmac.new(key.encode(),("jury-access/"+expiry).encode(),hashlib.sha256).hexdigest()

async def authorize(request):
    if not enabled():raise HTTPException(404)
    key=os.environ["TRIVENI_JURY_ACCESS_TOKEN"]
    expiry,_,mac=request.cookies.get("triveni_jury_access","").partition(".")
    if expiry.isascii() and expiry.isdigit() and len(expiry)<=12 and int(expiry)>time.time() and mac.isascii() and hmac.compare_digest(signature(key,expiry),mac):
        return
    auth=await basic(request)
    if not auth or auth.username!="jury" or not secrets.compare_digest(auth.password.encode(),key.encode()):
        raise HTTPException(401,"Jury presenter sign-in required.",headers={"WWW-Authenticate":'Basic realm="TRIVENI jury"'})

@router.get("/")
async def index(request:Request):
    await authorize(request)
    proc,ready=request.app.state.jury_listener
    headers={"Cache-Control":"private, no-store"}
    if proc.poll() is not None:
        raise HTTPException(503,"The jury workspace could not start. Check the service logs.",headers=headers)
    if ready.exists():
        result=FileResponse(ROOT/"dist"/"index.html",headers=headers)
    else:
        result=HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Opening TRIVENI jury cases</title><main><h1>Preparing the five jury cases</h1>'
            '<p>This page refreshes while the fictional workspace opens.</p></main></html>',
            headers={**headers,"Refresh":"4"})
    expiry=str(int(time.time())+14400)
    result.set_cookie("triveni_jury_access",expiry+"."+signature(os.environ["TRIVENI_JURY_ACCESS_TOKEN"],expiry),
                      path=PREFIX+"/",httponly=True,samesite="strict",secure=request.url.hostname not in {"localhost","127.0.0.1"},max_age=14400)
    return result

@router.get("/index.html")
def index_alias():
    return RedirectResponse(PREFIX+"/")

@router.get("/api/{path:path}",operation_id="jury_proxy_get")
@router.post("/api/{path:path}",operation_id="jury_proxy_post")
@router.head("/api/{path:path}",operation_id="jury_proxy_head")
async def proxy(path:str,request:Request):
    await authorize(request)
    if request.method=="POST" and (request.headers.get("sec-fetch-site")=="cross-site" or
        request.headers.get("origin") not in {None,"https://"+request.headers["host"],"http://"+request.headers["host"]}):
        raise HTTPException(403)
    proc,ready=request.app.state.jury_listener
    if proc.poll() is not None or not ready.exists():raise HTTPException(503,"Jury workspace is starting. Retry shortly.")
    port=int(ready.read_text())
    headers={k:v for k,v in request.headers.items() if k in {"content-type","x-case-token","x-room-token","x-jury-token","range"}}
    auth=request.headers.get("authorization","")
    if auth.startswith("Bearer "):headers["authorization"]=auth
    try:
        url=httpx.URL(scheme="http",host="127.0.0.1",port=port,path="/api/"+path,query=request.scope["query_string"])
        # IntakeLimits has already bounded POST bodies. GET/HEAD have no body to relay.
        body=await request.body() if request.method=="POST" else None
        forwarded=httpx.Request(request.method,url,headers=headers,content=body)
        r=await request.app.state.jury_client.send(forwarded)
    except httpx.RequestError as exc:
        raise HTTPException(503,"Jury workspace unavailable. Retry shortly.") from exc
    out={k:v for k,v in r.headers.items() if k in {"content-type","content-disposition","x-request-id"}}
    return Response(r.content,status_code=r.status_code,headers={**out,"Cache-Control":"private, no-store"})

def mount(app):
    app.include_router(router)
    # All assets are also public at the root. The API and index above require presenter access.
    app.mount(PREFIX,StaticFiles(directory=ROOT/"dist",check_dir=False),name="jury-assets")
