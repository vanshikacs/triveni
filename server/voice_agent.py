"""Opt-in per-speaker Agora Platform interpreter in an already authorized RTC room."""
import os
import re
import time
from uuid import UUID,uuid4
from typing import Literal
import httpx
from fastapi import APIRouter,HTTPException
from .coordination import AUTH,TOKEN,ROOM,membership,rtc_configured,record
from .cases import connection
from .operations import Form

router=APIRouter(prefix="/api")
def configured():
    try:UUID(os.getenv("AGORA_INTERPRETER_AGENT_ID",""))
    except ValueError:return False
    return rtc_configured() and all(os.getenv(k) for k in ("AGORA_CUSTOMER_ID","AGORA_CUSTOMER_SECRET"))

class Control(Form):
    action:Literal["start","status","stop"]

@router.post("/cases/{cid}/relay/{rid}/agent")
def control(cid:str,rid:str,body:Control,authorization:str=AUTH,x_case_token:str=TOKEN,x_room_token:str=ROOM):
    with connection(True) as db:
        row,actor,uid=membership(db,cid,rid,authorization,x_case_token,x_room_token)
        if not configured():
            raise HTTPException(503,"Voice interpreter unavailable. Use the text consultation.")
        current=db.execute("SELECT * FROM relay_agents WHERE room=? AND uid=? AND expires>?",(rid,uid,time.time())).fetchone()
        if not current and body.action!="start":return {"state":"INACTIVE"}
        if not current:
            db.execute("INSERT OR REPLACE INTO relay_agents VALUES(?,?,?,NULL,'STARTING',?)",(rid,uid,uuid4().hex,time.time()+125))
            record(db,row,actor,"voice_interpreter_requested","Participant consented to interpretation of their own audio.")
        current=db.execute("SELECT * FROM relay_agents WHERE room=? AND uid=?",(rid,uid)).fetchone()
    app=os.environ["AGORA_APP_ID"]
    url="https://preview.ai.agora.io/conversational-ai/v1/projects/"+app+"/sessions"
    session=current["session"]
    auth=(os.environ["AGORA_CUSTOMER_ID"],os.environ["AGORA_CUSTOMER_SECRET"])
    try:
        with httpx.Client(timeout=6,auth=auth,follow_redirects=False) as client:
            if session:
                if body.action=="stop":
                    r=client.post(url+"/"+session+"/stop")
                    if r.status_code!=404:r.raise_for_status()
                    state="STOPPING" if r.status_code!=404 else "STOPPED"
                else:
                    r=client.get(url+"/"+session)
                    if r.status_code==404:state="STOPPED"
                    else:
                        r.raise_for_status();state=r.json()["status"]
            elif body.action=="start":
                from agora_token_builder import RtcTokenBuilder
                # Human UIDs are below 2^31. Give each speaker's interpreter a distinct upper-half UID.
                agent_uid=2**31+uid
                token=RtcTokenBuilder.buildTokenWithUid(app,os.environ["AGORA_APP_CERTIFICATE"],rid,agent_uid,1,int(current["expires"]))
                r=client.post(url,headers={"Idempotency-Key":current["request_key"]},json={
                    "agent_id":os.environ["AGORA_INTERPRETER_AGENT_ID"],"transport":{"type":"rtc","channel":rid,"uid":str(agent_uid),
                    "token":token,"subscribe_uids":[str(uid)]},"lifecycle":{"max_duration_ms":120000,"idle_timeout_ms":30000}})
                r.raise_for_status()
                session=r.json()["agent_session_id"]
                if not re.fullmatch("[a-z0-9]{32}",session):raise ValueError("Invalid session ID")
                state=r.json()["status"]
            else:state="UNCONFIRMED"
        if state not in {"IDLE","STARTING","RUNNING","STOPPING","STOPPED","FAILED","UNCONFIRMED"}:raise ValueError("Invalid state")
    except (httpx.HTTPError,ValueError,KeyError,TypeError):
        with connection(True) as db:
            record(db,row,actor,"voice_interpreter_unavailable","Provider status unconfirmed. Text consultation available.")
        raise HTTPException(503,"Interpreter status unconfirmed. Recheck or continue by text.")
    with connection(True) as db:
        db.execute("UPDATE relay_agents SET session=?,state=? WHERE room=? AND uid=? AND request_key=?",(session,state,rid,uid,current["request_key"]))
        if current["state"]!=state or not current["session"] and session:
            record(db,row,actor,"voice_interpreter_status","Provider reported "+state,decision=state)
    return {"state":state}
