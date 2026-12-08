"""Optional pseudonymous citizen accounts and individually scoped recovery receipts."""
import json
from typing import Literal
import hashlib
import hmac
import secrets
import time
from fastapi.responses import Response
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field, SecretStr
from .cases import audit, connection, digest, owner, row_for
from .operations import Form, clean_photo

router=APIRouter(prefix="/api/citizen")

class Credentials(Form):
    alias:str=Field(pattern=r"^[A-Za-z0-9_-]{3,40}$")
    password:SecretStr=Field(min_length=12,max_length=128)

def derived(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=2**15,r=8,p=1,dklen=64,maxmem=64*1024*1024)

@router.post("/register")
def register(body:Credentials):
    alias=body.alias.lower()
    salt=secrets.token_bytes(16)
    verification=derived(body.password.get_secret_value(),salt)[:32]
    with connection(True) as db:
        if not db.execute("INSERT OR IGNORE INTO citizen_accounts VALUES(?,?,?)",(alias,salt,verification)).rowcount:
            raise HTTPException(409,"Choose another account alias.")
    return {"created":True}

@router.post("/login")
def login(body:Credentials):
    alias=body.alias.lower()
    with connection() as db:
        account=db.execute("SELECT * FROM citizen_accounts WHERE alias=?",(alias,)).fetchone()
    key=derived(body.password.get_secret_value(),account["salt"] if account else bytes(16))
    if not account or not hmac.compare_digest(key[:32],account["verification"]):
        raise HTTPException(403,"Invalid account credentials.")
    token=secrets.token_urlsafe(32)
    with connection(True) as db:
        db.execute("DELETE FROM citizen_sessions WHERE expires<=?",(time.time(),))
        db.execute("INSERT INTO citizen_sessions VALUES(?,?,?)",(digest(token),alias,time.time()+3600))
        tickets=[]
        for row in db.execute("SELECT c.id,c.receipt FROM triage_cases c JOIN citizen_wallet w ON w.case_id=c.id WHERE w.alias=?",(alias,)):
            secret=hmac.digest(key[32:],row["id"].encode(),"sha256").hex()
            db.execute("UPDATE citizen_wallet SET recovery_hash=? WHERE case_id=? AND alias=?",(digest(secret),row["id"],alias))
            tickets.append({"request_id":row["receipt"],"token":secret})
        return {"token":token,"receipts":tickets}

@router.post("/wallet/{cid}")
def connect(cid:str,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection(True) as db:
        session=db.execute("SELECT alias FROM citizen_sessions WHERE hash=? AND expires>?",(digest(authorization.removeprefix("Bearer ")),time.time())).fetchone()
        if not session:
            raise HTTPException(403,"Sign in again to save this receipt.")
        row=row_for(db,cid)
        owner(row,x_case_token)
        existing=db.execute("SELECT alias FROM citizen_wallet WHERE case_id=?",(cid,)).fetchone()
        if existing and existing["alias"]!=session[0]:
            raise HTTPException(409,"This case already has a linked account.")
        if not existing:
            db.execute("INSERT INTO citizen_wallet VALUES(?,?,NULL)",(cid,session[0]))
            audit(db,cid,"receipt_linked","citizen",decision="account wallet",reason="Owner requested private account recovery.")
    return {"linked":True}

@router.post("/logout")
def logout(authorization:str=Header(default="")):
    with connection(True) as db:
        db.execute("DELETE FROM citizen_sessions WHERE hash=?",(digest(authorization.removeprefix("Bearer ")),))
    return {"signed_out":True}

class Preferences(Form):
    display_name:str=Field(default="",max_length=60)
    district:str=Field(default="",max_length=120)
    locality:str=Field(default="",max_length=120)
    language:Literal["en","hi"]="en"
    avatar:Literal["initials","leaf","sun","flower"]="initials"
    public_ranking:bool=False
    notifications:bool=True
    large_text:bool=False
    reduce_motion:bool=False

def citizen_alias(db,authorization):
    session=db.execute("SELECT alias FROM citizen_sessions WHERE hash=? AND expires>?",
        (digest(authorization.removeprefix("Bearer ")),time.time())).fetchone()
    if not session:raise HTTPException(403,"Sign in again to manage your profile.")
    return session[0]

@router.get("/profile")
def get_preferences(authorization:str=Header(default="")):
    with connection() as db:
        alias=citizen_alias(db,authorization)
        row=db.execute("SELECT preferences FROM citizen_preferences WHERE alias=?",(alias,)).fetchone()
        saved=json.loads(row[0]) if row else Preferences().model_dump()
        return {**saved,"has_photo":bool(db.execute("SELECT 1 FROM citizen_avatars WHERE alias=?",(alias,)).fetchone())}

@router.post("/profile")
def save_preferences(body:Preferences,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        if body.district:
            from .intelligence import locations
            if locations().get(body.district,{}).get("kind")!="district":raise HTTPException(422,"Select a district in the local directory.")
        if body.public_ranking and not body.display_name.strip():raise HTTPException(422,"Choose a public display name first.")
        db.execute("INSERT INTO citizen_preferences VALUES(?,?) ON CONFLICT(alias) DO UPDATE SET preferences=excluded.preferences",
                   (alias,body.model_dump_json()))
        return {"saved":True}

class ProfilePhoto(Form):
    image:str|None=Field(default=None,max_length=900000)

@router.post("/profile/photo")
def update_photo(body:ProfilePhoto,authorization:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        if body.image is None:
            db.execute("DELETE FROM citizen_avatars WHERE alias=?",(alias,))
        else:
            photo=clean_photo(body.image)
            if not photo:raise HTTPException(422,"Choose a JPEG or PNG.")
            db.execute("INSERT INTO citizen_avatars VALUES(?,?) ON CONFLICT(alias) DO UPDATE SET image=excluded.image",(alias,photo))
    return {"saved":True}

@router.get("/profile/photo")
def profile_photo(authorization:str=Header(default="")):
    with connection() as db:
        alias=citizen_alias(db,authorization)
        row=db.execute("SELECT image FROM citizen_avatars WHERE alias=?",(alias,)).fetchone()
        if not row:raise HTTPException(404,"No profile photo saved.")
        return Response(row[0],media_type="image/jpeg",headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})
