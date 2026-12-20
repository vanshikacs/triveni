"""A password-protected mount for the existing fictional launcher in the same deployment."""
import asyncio
import hashlib
import hmac
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic
from fastapi.staticfiles import StaticFiles
from .datasets import ROOT, database_path

PREFIX="/jury-workspace"
PRESENTATION="/presentation"
router=APIRouter(prefix=PREFIX)
presentation_router=APIRouter(prefix=PRESENTATION)
basic=HTTPBasic(auto_error=False)

def enabled():
    return len(os.getenv("TRIVENI_JURY_ACCESS_TOKEN",""))>=32

def workspace_path():
    db=database_path().resolve()
    return db.with_name(db.name+".jury-workspace-v2")

def presentation_enabled():
    pin=os.getenv("TRIVENI_PRESENTATION_PIN","")
    return (os.getenv("TRIVENI_PRESENTATION_ENABLED")=="1" and len(os.getenv("TRIVENI_PRESENTATION_ACCESS_TOKEN",""))>=32
            and pin.isascii() and pin.isdecimal() and len(pin)==5)

def presentation_path():
    db=database_path().resolve()
    root=db.with_name(db.name+".up-rise")
    if root.is_symlink() or (root/"community.sqlite3").is_symlink() or ((root/"community.sqlite3").exists() and (root/"community.sqlite3").samefile(db)):
        raise RuntimeError("A separate presentation database is required.")
    return root

@asynccontextmanager
async def lifespan(app):
    async with AsyncExitStack() as stack:
        if enabled():await stack.enter_async_context(listener(app,False))
        if presentation_enabled():await stack.enter_async_context(listener(app,True))
        yield

@asynccontextmanager
async def listener(app,presentation):
    with tempfile.TemporaryDirectory(prefix="triveni-listener-") as tmp:
        ready=Path(tmp)/"port"
        # The worker receives no production secrets, recipient lists or database path.
        env={k:v for k,v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL","VIRTUAL_ENV"}}
        if presentation:
            gateway=secrets.token_urlsafe(40)
            env.update(TRIVENI_PRESENTATION_PIN=os.environ["TRIVENI_PRESENTATION_PIN"],TRIVENI_INTERNAL_GATEWAY=gateway)
            for name in ("MODEL_KEY","MODEL","ACCOUNTS","CITIZEN_CODES","LOCAL_MODEL","LOCAL_CONFIG"):
                value=os.getenv("TRIVENI_PRESENTATION_"+name)
                if value:env["TRIVENI_PRESENTATION_"+name]=value
            revision=os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("TRIVENI_RELEASE_COMMIT","")
            cmd=["scripts.community_demo","--workspace",str(presentation_path()),"--release","--commit",revision]
            app.state.presentation_gateway=gateway
        else:cmd=["scripts.jury_showcase","--workspace",str(workspace_path())]
        proc=subprocess.Popen([sys.executable,"-m",*cmd,"--port","0","--ready-file",str(ready)],cwd=ROOT,env=env,stdin=subprocess.DEVNULL)
        name="presentation" if presentation else "jury"
        setattr(app.state,name+"_listener",(proc,ready))
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=35) as client:
                setattr(app.state,name+"_client",client)
                yield
        finally:
            ready.with_suffix(".stop").touch()
            try:await asyncio.to_thread(proc.wait,15)
            except subprocess.TimeoutExpired:
                proc.kill()
                await asyncio.to_thread(proc.wait)

def signature(key,expiry):
    return hmac.new(key.encode(),("jury-access/"+expiry).encode(),hashlib.sha256).hexdigest()

async def authorize(request,presentation=False):
    if not (presentation_enabled() if presentation else enabled()):raise HTTPException(404)
    user="presenter" if presentation else "jury"
    key=os.environ["TRIVENI_PRESENTATION_ACCESS_TOKEN" if presentation else "TRIVENI_JURY_ACCESS_TOKEN"]
    expiry,_,mac=request.cookies.get("triveni_"+user+"_access","").partition(".")
    signing_key=user+":"+key if presentation else key
    if expiry.isascii() and expiry.isdigit() and len(expiry)<=12 and int(expiry)>time.time() and mac.isascii() and hmac.compare_digest(signature(signing_key,expiry),mac):
        return
    auth=await basic(request)
    if not auth or auth.username!=user or not secrets.compare_digest(auth.password.encode(),key.encode()):
        raise HTTPException(401,"Presenter sign-in required.",headers={"WWW-Authenticate":f'Basic realm="TRIVENI {user}"'})

@router.get("/")
async def index(request:Request):
    return await workspace_index(request,False)

@presentation_router.get("/")
async def presentation_index(request:Request):
    return await workspace_index(request,True)

async def workspace_index(request,presentation):
    await authorize(request,presentation)
    proc,ready=request.app.state.presentation_listener if presentation else request.app.state.jury_listener
    headers={"Cache-Control":"private, no-store"}
    if proc.poll() is not None:
        raise HTTPException(503,"The jury workspace could not start. Check the service logs.",headers=headers)
    if ready.exists():
        result=FileResponse(ROOT/"dist"/"index.html",headers=headers)
    else:
        if presentation:return HTMLResponse("<title>TRIVENI</title><p>Preparing the protected presentation workspace…</p>",headers={**headers,"Refresh":"3"})
        result=HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Opening TRIVENI jury cases</title><main><h1>Preparing the five jury cases</h1>'
            '<p>This page refreshes while the fictional workspace opens.</p></main></html>',
            headers={**headers,"Refresh":"4"})
    expiry=str(int(time.time())+14400)
    user="presenter" if presentation else "jury"
    key="presenter:"+os.environ["TRIVENI_PRESENTATION_ACCESS_TOKEN"] if presentation else os.environ["TRIVENI_JURY_ACCESS_TOKEN"]
    result.set_cookie("triveni_"+user+"_access",expiry+"."+signature(key,expiry),
                      path=(PRESENTATION if presentation else PREFIX)+"/",httponly=True,samesite="strict",secure=request.url.hostname not in {"localhost","127.0.0.1"},max_age=14400)
    return result

@router.get("/index.html")
def index_alias():
    return RedirectResponse(PREFIX+"/")

@presentation_router.get("/index.html")
def presentation_index_alias():
    return RedirectResponse(PRESENTATION+"/")

@router.get("/api/{path:path}",operation_id="jury_proxy_get")
@router.post("/api/{path:path}",operation_id="jury_proxy_post")
@router.head("/api/{path:path}",operation_id="jury_proxy_head")
async def proxy(path:str,request:Request):
    return await forward(path,request,False)

@presentation_router.get("/api/{path:path}",operation_id="presentation_proxy_get")
@presentation_router.post("/api/{path:path}",operation_id="presentation_proxy_post")
async def presentation_proxy(path:str,request:Request):
    return await forward(path,request,True)

async def forward(path,request,presentation):
    await authorize(request,presentation)
    if request.method=="POST" and (request.headers.get("sec-fetch-site")=="cross-site" or
        request.headers.get("origin") not in {None,"https://"+request.headers["host"],"http://"+request.headers["host"]}):
        raise HTTPException(403)
    proc,ready=request.app.state.presentation_listener if presentation else request.app.state.jury_listener
    if proc.poll() is not None or not ready.exists():raise HTTPException(503,"Jury workspace is starting. Retry shortly.")
    port=int(ready.read_text())
    headers={k:v for k,v in request.headers.items() if k in {"content-type","x-case-token","x-room-token","x-jury-token","range"}}
    auth=request.headers.get("authorization","")
    if auth.startswith("Bearer "):headers["authorization"]=auth
    if presentation:headers["x-triveni-gateway"]=request.app.state.presentation_gateway
    if path in {"citizen/login","citizen/logout","citizen/resume"}:
        device=request.cookies.get("triveni_citizen_device","")
        if device and re.fullmatch(r"[A-Za-z0-9_-]{40,64}",device):headers["cookie"]="triveni_citizen_device="+device
        if request.url.hostname not in {"localhost","127.0.0.1"}:headers["x-triveni-https"]="1"
    try:
        url=httpx.URL(scheme="http",host="127.0.0.1",port=port,path="/api/"+path,query=request.scope["query_string"])
        # IntakeLimits has already bounded POST bodies. GET/HEAD have no body to relay.
        body=await request.body() if request.method=="POST" else None
        forwarded=httpx.Request(request.method,url,headers=headers,content=body)
        client=request.app.state.presentation_client if presentation else request.app.state.jury_client
        r=await client.send(forwarded)
    except httpx.RequestError as exc:
        raise HTTPException(503,"Jury workspace unavailable. Retry shortly.") from exc
    out={k:v for k,v in r.headers.items() if k in {"content-type","content-disposition","x-request-id"}}
    if path in {"citizen/login","citizen/logout"} and r.headers.get("set-cookie","").startswith("triveni_citizen_device="):
        cookie=r.headers["set-cookie"]
        out["set-cookie"]=cookie if presentation else cookie.replace("Path=/api/citizen","Path=/jury-workspace/api/citizen")
    return Response(r.content,status_code=r.status_code,headers={**out,"Cache-Control":"private, no-store"})

def mount(app):
    app.include_router(presentation_router)
    app.mount(PRESENTATION,StaticFiles(directory=ROOT/"dist",check_dir=False),name="presentation-assets")
    app.include_router(router)
    # All assets are also public at the root. The API and index above require presenter access.
    app.mount(PREFIX,StaticFiles(directory=ROOT/"dist",check_dir=False),name="jury-assets")
