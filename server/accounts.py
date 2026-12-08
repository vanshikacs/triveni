"""Optional pseudonymous citizen accounts and individually scoped recovery receipts."""
import hashlib
import hmac
import secrets
import time
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field, SecretStr
from .cases import audit, connection, digest, owner, row_for
from .operations import Form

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
