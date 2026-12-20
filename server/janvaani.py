"""Signed channel adapters and an isolated interactive phone/WhatsApp exercise."""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import re

import time
from urllib.parse import parse_qs
from uuid import UUID, uuid4
from xml.etree.ElementTree import Element, SubElement, tostring
import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response
from pydantic import Field
from typing import Literal
from .cases import Intake, audit, connection, initialize, process, receive, row_for
from .datasets import channel_exercise, database_path
from .operations import Form, work, event

router=APIRouter(prefix="/api/janvaani")
YES={"yes","confirm","1","हाँ","हां","haan","ha"}
HELP="Immediate danger? Call 112 directly. "
def sign(key,value):
    return hmac.new(key.encode(),value.encode(),hashlib.sha256).hexdigest()

def provider_secret():
    key=os.getenv("TRIVENI_CHANNEL_SECRET","")
    if len(key)<32:raise HTTPException(503,"Configure TRIVENI_CHANNEL_SECRET.")
    return key

class Turn(Form):
    channel:Literal["telephone","whatsapp"]
    message:str=Field(min_length=1,max_length=4000)
    event_id:UUID

async def conversation(channel,who,key,message,event_id):
    handle=sign(key,channel+"/"+who)
    owner_key=sign(key,"owner/"+handle)
    now=time.time()
    with connection(True) as db:
        db.execute("INSERT OR IGNORE INTO channel_sessions(handle,channel,state,updated) VALUES(?,?,'new',?)",(handle,channel,now))
        old=db.execute("SELECT reply FROM channel_events WHERE handle=? AND event_id=?",(handle,event_id)).fetchone()
        if old:return json.loads(old[0])
        session=db.execute("SELECT * FROM channel_sessions WHERE handle=?",(handle,)).fetchone()
        state=session["state"]
        normalized=message.strip().casefold()
        cid=session["case_id"]
        reply=None
        if state=="confirm" and now-session["updated"]>86400:
            state="new"
            db.execute("UPDATE channel_sessions SET draft='' WHERE handle=?",(handle,))
            db.execute("DELETE FROM channel_context WHERE handle=?",(handle,))
        if state.startswith("registering/"):
            pass
        elif normalized in {"status","2","स्थिति"} and not cid:
            reply="There is no registered case on this channel yet. Describe the issue and its location."
        elif normalized in {"status","2","स्थिति"} and cid:
            row=row_for(db,cid)
            reply="Case "+cid+" · "+work(db,row["incident_id"])["status"].replace("_"," ")+"."
        elif normalized in {"new","नई शिकायत"}:
            state="new"
            db.execute("DELETE FROM channel_context WHERE handle=?",(handle,))
            reply="Describe the issue and the nearest landmark in your language."
        elif state=="registered" and normalized in {"start","hi","hello","0"}:
            reply=HELP+"Press 2 to hear your current case status. Say new to begin another report."
        elif state=="registered":
            if normalized in YES:reply="Your registered case ID is "+cid+"."
            else:
                from .operations import raise_signal
                ref=event(db,cid,"citizen","message",message)
                raise_signal(db,row_for(db,cid),message,"citizen")
                audit(db,cid,"channel_feedback","citizen",evidence_refs=[f"event:{ref}"],decision=channel)
                reply="Your update was saved to "+cid+"."
        elif state=="confirm" and normalized in YES:
            state="registering/"+str(uuid4())
        elif normalized in {"start","hello","hi","नमस्ते","0"} or normalized in YES:
            reply=HELP+"Describe the issue and its location. You can review the text before registration."
        else:
            state="confirm"
            db.execute("UPDATE channel_sessions SET draft=? WHERE handle=?",(message,handle))
            reply=HELP+"Report: "+message[:500]+". Say yes or press 1 to register. Send a replacement description to edit."
        db.execute("UPDATE channel_sessions SET state=?,updated=? WHERE handle=?",(state,now,handle))
        if reply is not None:
            result={"reply":reply,"state":state,"case_id":cid}
            db.execute("INSERT INTO channel_events VALUES(?,?,?)",(handle,event_id,json.dumps(result,ensure_ascii=False)))
            return result
        rid=UUID(state.split("/")[1])
        draft=session["draft"]
        context=db.execute("SELECT * FROM channel_context WHERE handle=?",(handle,)).fetchone()
        clarification=db.execute("SELECT answers,original FROM wa_questions WHERE handle=?",(handle,)).fetchone()
    receipt=receive(Intake(request_id=rid,text=draft,answers=json.loads(clarification[0]) if clarification else [],
                           location=context["location"] if context and context["location"] else draft[:300]),owner_key,channel=channel)
    cid=receipt["id"]
    with connection(True) as db:
        if db.execute("UPDATE channel_sessions SET state='registered',draft='',case_id=?,updated=? WHERE handle=? AND state=?",
                      (cid,time.time(),handle,state)).rowcount:
            if clarification:
                db.execute("INSERT OR IGNORE INTO wa_case_sources(case_id,original) VALUES(?,?)",(cid,clarification["original"] or draft))
            db.execute("""INSERT OR IGNORE INTO wa_case_links
                       SELECT ?,s.handle,s.opted_in AND EXISTS(SELECT 1 FROM wa_intake_consent a WHERE a.handle=s.handle)
                       FROM wa_subscriptions s WHERE s.handle=?""",(cid,handle))
            db.execute("DELETE FROM wa_intake_consent WHERE handle=?",(handle,))
            audit(db,cid,"channel_registered","citizen",decision=channel)
            if context and context["pending_photo"]:
                evidence="EV-"+uuid4().hex
                db.execute("INSERT INTO case_evidence(id,case_id,at,actor,caption,jpeg) VALUES(?,?,?,'citizen',?,?)",
                           (evidence,cid,time.time(),context["caption"] or "Citizen-submitted channel photo",context["pending_photo"]))
                audit(db,cid,"evidence_added","citizen",evidence_refs=[evidence],decision=evidence)
            db.execute("DELETE FROM channel_context WHERE handle=?",(handle,))
        result={"state":"registered","case_id":cid,"reply":HELP+"Complaint registered. Case ID "+cid+". Send status or press 2 for updates."}
        db.execute("INSERT OR IGNORE INTO channel_events VALUES(?,?,?)",(handle,event_id,json.dumps(result)))
    try:await process(cid,owner_key,"",only_received=True)
    except HTTPException as exc:
        if exc.status_code!=409:raise
    return result

@router.post("/exercise")
async def exercise(body:Turn,x_case_token:str=Header(min_length=32,max_length=160)):
    scope=channel_exercise.set(True)
    try:
        ready=False
        if database_path().exists():
            with connection() as db:ready=bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='eligible_case_recognition'").fetchone())
        if not ready:initialize()
        return await conversation(body.channel,"browser",x_case_token,body.message,str(body.event_id))
    finally:channel_exercise.reset(scope)

def xml(reply,*,sms=None,handoff=None):
    root=Element("Response")
    if sms:
        recipient,sender,body=sms
        SubElement(root,"Sms",{"to":recipient,"from":sender}).text=body
    if handoff:
        SubElement(root,"Say").text="Transferring your call to the configured assistance desk."
        SubElement(root,"Dial",timeout="20").text=handoff
        return Response(tostring(root,encoding="utf-8"),media_type="application/xml")
    gather=SubElement(root,"Gather",input="dtmf speech",numDigits="1",speechTimeout="auto",
                      action="/api/janvaani/telephone",method="POST",language=os.getenv("TRIVENI_CALL_LANGUAGE","hi-IN"))
    SubElement(gather,"Say",language=os.getenv("TRIVENI_CALL_LANGUAGE","hi-IN")).text=reply
    SubElement(root,"Say").text="You can call again to continue."
    return Response(tostring(root,encoding="utf-8"),media_type="application/xml")

@router.post("/telephone")
async def telephone(request:Request):
    url=os.getenv("TRIVENI_TWILIO_WEBHOOK_URL","")
    auth=os.getenv("TWILIO_AUTH_TOKEN","")
    if not url or not auth:raise HTTPException(503,"Configure TWILIO_AUTH_TOKEN and TRIVENI_TWILIO_WEBHOOK_URL.")
    data=parse_qs((await request.body()).decode(),keep_blank_values=True)
    signed=url+"".join(k+v for k in sorted(data) for v in sorted(set(data[k])))
    from twilio.request_validator import RequestValidator
    from starlette.datastructures import FormData
    params=FormData([(k,v) for k,items in data.items() for v in items])
    if not RequestValidator(auth).validate(url,params,request.headers.get("X-Twilio-Signature","")):raise HTTPException(403,"Invalid provider signature.")
    form={k:v[0] for k,v in data.items()}
    if not form.get("From") or not form.get("CallSid"):raise HTTPException(422,"Missing call identity.")
    msg=form.get("SpeechResult") or form.get("Digits") or "start"
    key=provider_secret()
    eid=sign(key,form["CallSid"]+"/"+request.headers.get("I-Twilio-Idempotency-Token",hashlib.sha256(signed.encode()).hexdigest()))
    sms_sender=os.getenv("TRIVENI_SMS_FROM","")
    transfer=os.getenv("TRIVENI_ASSISTANCE_NUMBER","")
    number=r"\+[1-9]\d{6,14}"
    if msg.strip().casefold() in {"9","operator","operator please"}:
        if re.fullmatch(number,transfer):return xml("",handoff=transfer)
        return xml(HELP+"A human assistance desk has not been configured. Describe the issue to register it.")
    sms_requested=msg.strip().casefold() in {"3","sms"}
    result=await conversation("telephone",form["From"],key,"2" if sms_requested else msg,eid)
    sms=None
    if sms_requested and result["case_id"] and re.fullmatch(number,sms_sender) and re.fullmatch(number,form["From"]):
        sms=(form["From"],sms_sender,"TRIVENI case "+result["case_id"])
    prompt=result["reply"]
    if result["case_id"] and re.fullmatch(number,sms_sender):prompt+=" Press 3 for an SMS receipt."
    if re.fullmatch(number,transfer):prompt+=" Press 9 for a human operator."
    return xml(prompt,sms=sms)

@router.get("/whatsapp")
def subscribe(request:Request):
    q=request.query_params
    key=os.getenv("TRIVENI_WHATSAPP_VERIFY_TOKEN","")
    if not key or q.get("hub.mode")!="subscribe" or not hmac.compare_digest(key,q.get("hub.verify_token","")):
        raise HTTPException(403,"Subscription verification failed.")
    return PlainTextResponse(q.get("hub.challenge",""))

@router.post("/whatsapp")
async def whatsapp(request:Request):
    raw=await request.body()
    secret=os.getenv("META_APP_SECRET","")
    if not secret:raise HTTPException(503,"Configure META_APP_SECRET.")
    if not hmac.compare_digest("sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest(),request.headers.get("X-Hub-Signature-256","")):
        raise HTTPException(403,"Invalid provider signature.")
    token=os.getenv("WHATSAPP_ACCESS_TOKEN","")
    phone=os.getenv("WHATSAPP_PHONE_NUMBER_ID","")
    version=os.getenv("TRIVENI_META_GRAPH_VERSION","")
    if not token or not phone.isdigit() or not version.startswith("v") or not version[1:].replace(".","").isdigit():
        raise HTTPException(503,"Configure WHATSAPP_ACCESS_TOKEN, WHATSAPP_PHONE_NUMBER_ID and TRIVENI_META_GRAPH_VERSION.")
    key=provider_secret()
    async with httpx.AsyncClient(timeout=10,follow_redirects=False) as client:
        for entry in json.loads(raw).get("entry",[]):
            for change in entry.get("changes",[]):
                val=change.get("value",{})
                if val.get("metadata",{}).get("phone_number_id")!=phone:continue
                for m in val.get("messages",[]):
                    sender=m["from"];kind=m.get("type")
                    audio_requested=kind=="text" and m["text"]["body"].strip().casefold() in {"audio status","speak status","आवाज में स्थिति"}
                    if kind=="text":
                        result=await conversation("whatsapp",sender,key,"status" if audio_requested else m["text"]["body"][:4000],m["id"])
                    elif kind in {"location","audio","image"}:
                        from .channel_media import incoming_media
                        try:result=await incoming_media(client,version,token,key,m)
                        except HTTPException:
                            result={"reply":HELP+"Please send a text description. "+("Voice transcription is currently unavailable." if kind=="audio" else "This attachment could not be accepted.")}
                    else:result={"reply":"Send text, a voice note, a photo or an incident location."}
                    message={"type":"text","text":{"body":result["reply"]}}
                    if audio_requested and result.get("case_id"):
                        from .channel_media import spoken_receipt
                        try:media_id=await spoken_receipt(client,version,phone,token,result["reply"])
                        except (httpx.HTTPError,ValueError):media_id=None
                        if media_id:message={"type":"audio","audio":{"id":media_id}}
                    response=await client.post(f"https://graph.facebook.com/{version}/{phone}/messages",headers={"Authorization":"Bearer "+token},
                        json={"messaging_product":"whatsapp","to":sender,**message})
                    if not response.is_success:raise HTTPException(503,"WhatsApp acknowledgement pending; provider may retry.")
    return {"received":True}

@router.post("/transcribe")
async def transcribe(request:Request):
    return await transcribe_bytes(await request.body(),request.headers.get("content-type","").split(";")[0])

async def transcribe_bytes(content,mime):
    key=os.getenv("TRIVENI_STT_API_KEY","")
    if not key:raise HTTPException(503,"Configure TRIVENI_STT_API_KEY for audio transcription. You can type the report.")
    mime=mime.split(";")[0]
    ext={"audio/webm":"webm","audio/mp4":"m4a","audio/mpeg":"mp3","audio/wav":"wav","audio/ogg":"ogg"}.get(mime)
    if not ext:raise HTTPException(415,"Choose WebM, MP4, MP3, WAV or OGG audio.")

    if not content or len(content)>2_000_000:raise HTTPException(413,"Choose a clip up to 2 MB.")
    try:
        async with httpx.AsyncClient(timeout=18,follow_redirects=False) as client:
            r=await asyncio.wait_for(client.post("https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization":"Bearer "+key},data={"model":os.getenv("TRIVENI_STT_MODEL") or "whisper-1"},
                files={"file":("report."+ext,content,mime)}),20)
            r.raise_for_status()
            text=r.json().get("text")
            if not isinstance(text,str) or not text.strip():raise ValueError()
            return {"text":text.strip()[:4000],"source":"provider_transcription"}
    except (httpx.HTTPError,ValueError,TimeoutError) as exc:
        raise HTTPException(503,"Transcription unavailable. Keep the recording and retry or enter text.") from exc
