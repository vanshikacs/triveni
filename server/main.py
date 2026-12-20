"""TRIVENI intake and structured extraction service. Run uvicorn server.main:app."""
from contextlib import asynccontextmanager
import asyncio
import hashlib
import os
import re
import secrets
import sqlite3
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from .cases import Intake, connection, initialize, process, receive, request_ref, request_method, request_path, router
from .datasets import ROOT, database_path, read_demo
from .model import settings
from .operations import router as work_router
from .governance import router as state_router
from .limits import IntakeLimits
from .coordination import router as coordination_router
from .accounts import router as accounts_router
from .jury import router as jury_router
from .insights import router as insights_router
from .voice_agent import router as voice_router
from . import jury_host
from .tactical import router as tactical_router
from .command_center import router as command_center_router
from .oversight import router as oversight_router
from .janvaani import router as channel_router
from .notifications import router as notification_router, worker as notification_worker

async def recovery_worker():
    from .cases import recover_pending
    import logging
    while True:
        try:
            await recover_pending()
        except Exception:
            logging.getLogger(__name__).warning("Pending analysis scan failed. Retrying in 30 seconds.")
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app):
    initialize()
    worker=asyncio.create_task(notification_worker())
    recovery=asyncio.create_task(recovery_worker())
    from .web_push import worker as push_worker
    push=asyncio.create_task(push_worker())
    try:
        async with jury_host.lifespan(app):yield
    finally:
        worker.cancel()
        recovery.cancel()
        push.cancel()
        await asyncio.gather(worker,recovery,push,return_exceptions=True)


app = FastAPI(title="TRIVENI intake and safety", version="2.0", lifespan=lifespan)
origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:4173")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in origins.split(",") if o.strip()],
                   allow_methods=["POST","GET"], allow_headers=["Authorization","Content-Type","X-Case-Token","X-Room-Token","X-Jury-Token"])
app.add_middleware(IntakeLimits)
app.include_router(command_center_router)
app.include_router(oversight_router)
app.include_router(channel_router)
from .contributions import router as contributions_router
from .communications import router as communications_router
from .performance import router as performance_router
from .status_audio import router as status_audio_router
app.include_router(status_audio_router)
app.include_router(performance_router)
app.include_router(communications_router)
app.include_router(contributions_router)
app.include_router(notification_router)
app.include_router(router)
app.include_router(work_router)
app.include_router(state_router)
app.include_router(coordination_router)
app.include_router(accounts_router)
from .system_overview import router as database_router
app.include_router(database_router)
from .community import router as community_router
from .web_push import router as push_router
app.include_router(community_router)
app.include_router(push_router)
app.include_router(jury_router)
app.include_router(insights_router)
app.include_router(voice_router)
app.include_router(tactical_router)
from .geography import router as geography_router
app.include_router(geography_router)
from .briefs import router as briefs_router
from .notice_feed import router as notices_router
from .twilio_wa import router as wa_router
app.include_router(briefs_router)
app.include_router(notices_router)
app.include_router(wa_router)
jury_host.mount(app)


@app.middleware("http")
async def request_metadata(request:Request,call_next):
    presentation=getattr(app.state,"presentation",None)
    if presentation and not secrets.compare_digest(request.headers.get("x-triveni-gateway","").encode(),presentation.gateway.encode()):
        return JSONResponse({"detail":"Presenter access required."},status_code=403)
    token=request_ref.set(uuid4().hex)
    method=request_method.set(request.method)
    path=request_path.set(request.url.path)
    try:
        response=await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
            response.headers["X-Request-ID"]=request_ref.get()
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response
    finally:
        request_path.reset(path)
        request_method.reset(method)
        request_ref.reset(token)


@app.get("/api/health")
def health():
    with connection() as db:
        db.execute("SELECT id FROM triage_cases LIMIT 1").fetchone()
    _, key, model = settings()
    return {"ok":True, "fictional_workspace":bool(getattr(app.state,"jury_workspace",False)), "jury_available":jury_host.enabled(),
            "presentation_available":jury_host.presentation_enabled(),"presentation_tenant":bool(getattr(app.state,"presentation",None)),
            "llm_configured":bool(key), "model":model if key else None}


@app.get("/api/ready", tags=["Operations"])
def readiness():
    """Verify writable storage and the required migration before the service receives traffic."""
    with connection(True) as db:
        if not db.execute("SELECT 1 FROM schema_versions WHERE version=21").fetchone():
            raise HTTPException(503,"Database migration pending.")
        db.execute("UPDATE schema_versions SET applied=applied WHERE version=-1")
    return {"ready":True}


@app.get("/api/release", tags=["Operations"])
def release():
    revision = os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("TRIVENI_RELEASE_COMMIT", "")
    entry = ROOT / "dist" / "index.html"
    return {"version":"up-rise-1.1","commit":revision if re.fullmatch(r"[0-9a-f]{40}", revision) else None,
            "frontend_sha256":hashlib.sha256(entry.read_bytes()).hexdigest() if entry.is_file() else None}


@app.exception_handler(sqlite3.Error)
async def storage_failure(request: Request, exc: sqlite3.Error):
    return JSONResponse({"detail":"Storage unavailable. Retry with the same receipt."},status_code=503)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Pydantic errors can include the full submitted text, upload or credential.
    return JSONResponse({"detail":"Invalid request. Check the required fields and their lengths."},status_code=422)


@app.get("/api/datasets/demo")
def demo_catalog():
    try:
        return read_demo(database_path())
    except (sqlite3.Error, KeyError) as exc:
        raise HTTPException(503, "Demo dataset unavailable. Run python -m server.datasets.") from exc


class AnalyzeIn(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=4000)
    location: str = Field(default="", max_length=300)


@app.post("/api/analyze", deprecated=True)
async def analyze(body: AnalyzeIn):
    """Compatibility for one-shot extraction. New callers use the recoverable /cases receipt protocol."""
    token = secrets.token_urlsafe(32)
    rid=uuid4()
    receipt = receive(Intake(request_id=rid, text=body.text, location=body.location), token)
    case = await process(receipt["id"], token, "")
    d = case["current"]
    return {**d, "case_id":case["id"], "receipt":{"request_id":str(rid),"token":token},
            "engine":case["run_info"], "complaint_summary":d["summary"],
            "issue_category":d["category"], "human_review_required":case["stage"] != "recommended"}


if os.getenv("TRIVENI_SERVE_WEB") == "1":
    app.mount("/", StaticFiles(directory=ROOT/"dist",html=True),name="web")
