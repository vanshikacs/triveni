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

def issue_recovery(db, alias):
    code = secrets.token_urlsafe(32)
    db.execute("UPDATE citizen_identity SET recovery_hash=? WHERE alias=?", (digest(code), alias))
    return code

@router.post("/register")
def register(body:Credentials):
    alias=body.alias.lower()
    salt=secrets.token_bytes(16)
    verification=derived(body.password.get_secret_value(),salt)[:32]
    with connection(True) as db:
        if not db.execute("INSERT OR IGNORE INTO citizen_accounts VALUES(?,?,?)",(alias,salt,verification)).rowcount:
            raise HTTPException(409,"Choose another account alias.")
        return {"created":True, "recovery_code":issue_recovery(db, alias)}

class Recovery(Credentials):
    recovery_code: SecretStr = Field(min_length=32, max_length=128)

@router.post("/recover")
def recover(body: Recovery):
    alias = body.alias.lower()
    salt = secrets.token_bytes(16)
    verification = derived(body.password.get_secret_value(), salt)[:32]
    with connection(True) as db:
        code_hash = digest(body.recovery_code.get_secret_value())
        changed = db.execute("UPDATE citizen_identity SET recovery_hash=NULL WHERE alias=? AND recovery_hash=?",
                             (alias, code_hash)).rowcount
        if not changed:
            raise HTTPException(403, "Invalid account or recovery code.")
        db.execute("UPDATE citizen_accounts SET salt=?, verification=? WHERE alias=?", (salt, verification, alias))
        db.execute("DELETE FROM citizen_sessions WHERE alias=?", (alias,))
        db.execute("UPDATE citizen_wallet SET recovery_hash=NULL WHERE alias=?", (alias,))
        return {"recovery_code":issue_recovery(db, alias)}

@router.post("/recovery-code")
def rotate_recovery(authorization: str = Header(default="")):
    with connection(True) as db:
        return {"recovery_code":issue_recovery(db, citizen_alias(db, authorization))}

def account_receipts(db, alias, token):
    tickets = []
    for row in db.execute("""SELECT c.id,c.receipt FROM citizen_wallet w JOIN triage_cases c ON c.id=w.case_id
                             WHERE w.alias=? ORDER BY c.received DESC""", (alias,)):
        secret = hmac.digest(token.encode(), row["id"].encode(), "sha256").hex()
        db.execute("INSERT OR IGNORE INTO wallet_grants VALUES(?,?,?)", (digest(token), row["id"], digest(secret)))
        tickets.append({"request_id": row["receipt"], "token": secret})
    return tickets

@router.post("/receipts")
def sync_receipts(authorization: str = Header(default="")):
    with connection(True) as db:
        alias = citizen_alias(db, authorization)
        return {"receipts":account_receipts(db, alias, authorization[7:])}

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
        if not db.execute("SELECT 1 FROM citizen_accounts WHERE alias=? AND verification=?", (alias,key[:32])).fetchone():
            raise HTTPException(403,"Account credentials changed. Sign in again.")
        db.execute("DELETE FROM citizen_sessions WHERE expires<=?",(time.time(),))
        db.execute("INSERT INTO citizen_sessions VALUES(?,?,?)",(digest(token),alias,time.time()+3600))
        db.execute("UPDATE citizen_wallet SET recovery_hash=NULL WHERE alias=? AND recovery_hash IS NOT NULL",(alias,))
        return {"token":token,"receipts":account_receipts(db,alias,token)}

def link_receipt(db, cid, alias):
    parent=db.execute("SELECT parent FROM child_tickets WHERE child=?",(cid,)).fetchone()
    if parent:
        raise HTTPException(409,"Link the original complaint receipt to include all its child tickets.")
    if db.execute("INSERT OR IGNORE INTO citizen_wallet VALUES(?,?,NULL)", (cid,alias)).rowcount:
        audit(db,cid,"receipt_linked","citizen",decision="account wallet",reason="Saved to the authenticated citizen account.")
    elif db.execute("SELECT alias FROM citizen_wallet WHERE case_id=?",(cid,)).fetchone()[0] != alias:
        raise HTTPException(409,"This case already has a linked account.")

@router.post("/wallet/{cid}")
def connect(cid:str,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    with connection(True) as db:
        alias=citizen_alias(db,authorization)
        row=row_for(db,cid)
        owner(row,x_case_token)
        link_receipt(db,cid,alias)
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
    if not authorization.startswith("Bearer "):
        raise HTTPException(403,"Sign in again to access your account.")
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
