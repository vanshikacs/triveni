"""Private, expiring synthetic exercises. Workers can reach only a disposable SQLite snapshot."""
import hashlib
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
from .datasets import database_path,ROOT
from .operations import Form

router=APIRouter(prefix="/api/jury")
slots=threading.BoundedSemaphore(2)
TOURS={"civic":5,"pipeline":3,"emergency":5,"correction":4,"recognition":6,"splitting":2,"inspection":3,"channels":3}

def registry():
    path=database_path().with_suffix(".jury.sqlite3")
    if path==database_path():
        raise RuntimeError("Jury storage must be separate")
    db=sqlite3.connect(path,timeout=5)
    db.row_factory=sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS tours(key TEXT PRIMARY KEY,scenario TEXT NOT NULL,step INTEGER NOT NULL,
              expires REAL NOT NULL,snapshot BLOB,view TEXT NOT NULL)""")
    return db

class Start(Form):
    scenario:Literal["civic","pipeline","emergency","correction","recognition","splitting","inspection","channels"]

class Advance(Form):
    step:int=Field(ge=0,le=6)

def hashed(token):
    return hashlib.sha256(token.encode()).hexdigest()

def load(db,token):
    row=db.execute("SELECT * FROM tours WHERE key=? AND expires>?",(hashed(token),time.time())).fetchone()
    if not row:
        raise HTTPException(404,"Jury session expired. Start a new exercise.")
    return row

@router.post("/start")
def start(body:Start):
    token=secrets.token_urlsafe(32)
    with closing(registry()) as db,db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM tours WHERE expires<=?",(time.time(),))
        if db.execute("SELECT count(*) FROM tours").fetchone()[0]>=64:
            raise HTTPException(429,"Jury sessions are busy. Retry later.")
        view=dict(scenario=body.scenario,step=0,total=TOURS[body.scenario],events=[],cases=0,incidents=0)
        db.execute("INSERT INTO tours VALUES(?,?,0,?,NULL,?)",(hashed(token),body.scenario,time.time()+3600,json.dumps(view)))
        return {**view,"token":token}

@router.get("/session")
def current(x_jury_token:str=Header(default="")):
    with closing(registry()) as db:
        return json.loads(load(db,x_jury_token)["view"])

@router.post("/advance")
def advance(body:Advance,x_jury_token:str=Header(default="")):
    with closing(registry()) as db:
        row=load(db,x_jury_token)
    if body.step!=row["step"] or row["step"]>=TOURS[row["scenario"]]:
        return json.loads(row["view"])
    if not slots.acquire(blocking=False):
        raise HTTPException(429,"Another exercise is running. Retry this step.")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"jury.sqlite3"
            if row["snapshot"]:
                path.write_bytes(row["snapshot"])
            env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","TMPDIR","LANG","LC_ALL","VIRTUAL_ENV"}}
            env.update(TRIVENI_DATA_DB=str(path),PYTHONIOENCODING="utf-8",TRIVENI_DEMO_MODE="1",TRIVENI_SERVE_WEB="0")
            proc=subprocess.run([sys.executable,"-m","server.jury_worker"],cwd=ROOT,env=env,
                input=json.dumps([row["scenario"],body.step,x_jury_token]),capture_output=True,text=True,encoding="utf8",timeout=25)
            if proc.returncode:
                raise HTTPException(503,"Exercise interrupted. Your last completed step is preserved.")
            result=json.loads(proc.stdout.splitlines()[-1])
            result.update(step=body.step+1,total=TOURS[row["scenario"]],scenario=row["scenario"])
            with closing(registry()) as db,db:
                db.execute("UPDATE tours SET snapshot=?,step=?,view=? WHERE key=? AND step=?",
                           (path.read_bytes(),result["step"],json.dumps(result),row["key"],body.step))
                return json.loads(load(db,x_jury_token)["view"])
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(503,"Exercise timed out. Retry this step.") from exc
    finally:
        slots.release()

@router.post("/reset")
def reset(x_jury_token:str=Header(default="")):
    with closing(registry()) as db,db:
        row=load(db,x_jury_token)
        db.execute("DELETE FROM tours WHERE key=?",(row["key"],))
    return {"reset":True}
