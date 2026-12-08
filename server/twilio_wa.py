"""Signed Twilio WhatsApp adapter over the shared JanVaani conversation and incident store."""
import base64
import hashlib
import hmac
import json
import os
import re
import time
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4
import httpx
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response
from .cases import audit, connection, digest
from .janvaani import conversation, provider_secret, sign, transcribe_bytes
from .operations import clean_photo, upload, Evidence
from .model import assess
from .clarifications import next_question
from .cases import Intake

router=APIRouter(prefix="/api/janvaani/twilio")
BASE="/api/janvaani/twilio"
STATES={"accepted":1,"queued":1,"sending":2,"sent":3,"delivered":4,"read":5,"failed":4,"undelivered":4}
UPDATES={"department_recommended","assignment_accepted","clarification_requested","department_update","status_updated","resolution_submitted","complaint_reopened","overdue_review"}
def origin():
    return (os.getenv("PUBLIC_BASE_URL") or os.getenv("TRIVENI_PUBLIC_ORIGIN") or "").rstrip("/")
def mode():
    value=os.getenv("TRIVENI_WHATSAPP_MODE","")
    required=("TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_WHATSAPP_FROM","TRIVENI_CHANNEL_SECRET")
    return value if value in {"sandbox","production"} and all(os.getenv(k) for k in required) and len(os.getenv("TRIVENI_CHANNEL_SECRET",""))>=32 and re.fullmatch(r"whatsapp:\+[1-9]\d{6,14}",os.getenv("TWILIO_WHATSAPP_FROM","")) and origin().startswith("https://") else "unconfigured"
def vault():
    return Fernet(base64.urlsafe_b64encode(hmac.digest(provider_secret().encode(),b"twilio-channel-storage","sha256")))
@router.get("/status")
def configuration():return {"mode":mode()}
async def signed(request):
    if mode()=="unconfigured":raise HTTPException(503,"WhatsApp sender is unconfigured.")
    raw=await request.body()
    if len(raw)>16000:raise HTTPException(413,"Message form is too large.")
    try:values=parse_qs(raw.decode("utf8",errors="replace"),keep_blank_values=True,max_num_fields=90)
    except ValueError:raise HTTPException(422,"Invalid provider form.")
    url=origin()+request.url.path
    if request.url.query:url+="?"+request.url.query
    message=url+"".join(k+v for k in sorted(values) for v in sorted(set(values[k])))
    signature=base64.b64encode(hmac.digest(os.environ["TWILIO_AUTH_TOKEN"].encode(),message.encode(),"sha1")).decode()
    if not hmac.compare_digest(signature,request.headers.get("X-Twilio-Signature","")):raise HTTPException(403,"Invalid provider signature.")
    form={k:v[0] for k,v in values.items()}
    if form.get("AccountSid")!=os.environ["TWILIO_ACCOUNT_SID"]:raise HTTPException(403,"Unknown provider account.")
    return form

@router.post("/inbound")
async def inbound(request:Request):
    form=await signed(request);sender=form.get("From","");sid=form.get("MessageSid","")
    if form.get("To")!=os.environ["TWILIO_WHATSAPP_FROM"] or not re.fullmatch(r"whatsapp:\+[1-9]\d{6,14}",sender) or not re.fullmatch(r"(SM|MM)[0-9a-fA-F]{32}",sid):
        raise HTTPException(422,"Sender or message identity unavailable.")
    handle=sign(provider_secret(),"whatsapp/twilio/"+sender);now=time.time()
    fields={k:form[k] for k in ("Body","Latitude","Longitude","MediaUrl0","MediaContentType0") if k in form}
    with connection(True) as db:
        job=db.execute("INSERT OR IGNORE INTO wa_inbound(sid,handle,received,payload) VALUES(?,?,?,?)",(sid,handle,now,vault().encrypt(json.dumps(fields).encode())))
        if job.rowcount:
            db.execute("INSERT INTO wa_subscriptions(handle,address_cipher,last_inbound) VALUES(?,?,?) ON CONFLICT(handle) DO UPDATE SET last_inbound=excluded.last_inbound",
                       (handle,vault().encrypt(sender.encode()),now))
            if form.get("Body","").strip().casefold() in {"stop","updates off","बंद"}:db.execute("UPDATE wa_subscriptions SET opted_in=0 WHERE handle=?",(handle,))
    return Response("<Response/>",media_type="application/xml")

def queue_update(db,cid,event,key):
    if event not in UPDATES:return
    db.execute("""INSERT OR IGNORE INTO wa_jobs(handle,case_id,event,dedup,created)
        SELECT s.handle,?,?,?,? FROM channel_sessions s JOIN wa_subscriptions w ON s.handle=w.handle
        WHERE w.opted_in=1 AND (s.case_id=? OR EXISTS(SELECT 1 FROM channel_events e WHERE e.handle=s.handle
        AND json_extract(e.reply,'$.case_id')=? AND json_extract(e.reply,'$.state')='registered'))""",(cid,event,key,time.time(),cid,cid))

async def media(client,url):
    account=os.environ["TWILIO_ACCOUNT_SID"];parsed=urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc!="api.twilio.com" or not re.fullmatch("/2010-04-01/Accounts/"+re.escape(account)+r"/Messages/(?:SM|MM)[a-fA-F0-9]{32}/Media/ME[a-fA-F0-9]{32}",parsed.path):
        raise ValueError("Unrecognized media source")
    auth=(account,os.environ["TWILIO_AUTH_TOKEN"])
    for _ in range(2):
        async with client.stream("GET",url,auth=auth,follow_redirects=False) as response:
            if response.is_redirect:
                url=response.headers.get("location","");target=urlsplit(url)
                if target.scheme!="https" or not (target.hostname or "").endswith(".twiliocdn.com"):raise ValueError("Unavailable media redirect")
                auth=None;continue
            response.raise_for_status()
            mime=response.headers.get("content-type","").split(";")[0]
            if mime not in {"image/jpeg","image/png","audio/mpeg","audio/mp4","audio/ogg","audio/wav","audio/webm"}:raise ValueError("Unsupported media")
            data=bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data)>2*1024*1024:raise ValueError("Media too large")
            return bytes(data),mime
    raise ValueError("Unavailable media")

async def turn(client,job,address):
    h=job["handle"];sid=job["sid"];key=provider_secret();who="twilio/"+address
    data=json.loads(vault().decrypt(job["payload"]));body=data.get("Body","")[:4000].strip()
    with connection(True) as db:
        db.execute("INSERT OR IGNORE INTO channel_sessions(handle,channel,state,updated) VALUES(?,'whatsapp','new',?)",(h,time.time()))
        db.execute("INSERT OR IGNORE INTO channel_context(handle) VALUES(?)",(h,))
        session=db.execute("SELECT * FROM channel_sessions WHERE handle=?",(h,)).fetchone()
        query=re.fullmatch(r"(?:status|स्थिति)\s+(TC-[0-9a-f]{32})",body,re.I)
        if query:
            from .operations import work
            cid="TC-"+query[1][3:].lower()
            row=db.execute("SELECT incident_id FROM triage_cases WHERE id=? AND owner_hash=?",(cid,digest(sign(key,"owner/"+h)))).fetchone()
            if not row:return "This case is unavailable to this WhatsApp sender.",None
            return cid+" · "+work(db,row["incident_id"])["status"].replace("_"," "),cid
        if body.casefold() in {"updates on","start updates","stop","updates off","बंद"}:
            enabled=body.casefold() in {"updates on","start updates"}
            db.execute("UPDATE wa_subscriptions SET opted_in=? WHERE handle=?",(enabled,h))
            return ("WhatsApp updates enabled. Send STOP to turn them off." if enabled else "WhatsApp updates stopped."),session["case_id"]
        if "Latitude" in data and "Longitude" in data:
            lat,lon=float(data["Latitude"]),float(data["Longitude"])
            if not(-90<=lat<=90 and -180<=lon<=180):raise ValueError("Invalid pin")
            db.execute("UPDATE channel_context SET location=? WHERE handle=?",(f"GPS {lat}, {lon}",h))
            if not body:return "Location saved. Describe the issue, or confirm a pending report with YES.",session["case_id"]
    if data.get("MediaUrl0"):
        raw,mime=await media(client,data["MediaUrl0"])
        if mime.startswith("audio/"):body=(await transcribe_bytes(raw,mime))["text"]
        else:
            encoded=base64.b64encode(raw).decode();photo=clean_photo(encoded)
            if session["state"]=="registered" and session["case_id"]:
                ident=UUID(bytes=hashlib.sha256(sid.encode()).digest()[:16])
                upload(session["case_id"],Evidence(upload_id=ident,caption=(body or "Citizen photo")[:500],image=encoded),"",sign(key,"owner/"+h))
                return "Photo saved to "+session["case_id"],session["case_id"]
            with connection(True) as db:db.execute("UPDATE channel_context SET pending_photo=?,caption=?,media_id=? WHERE handle=?",(photo,(body or "Citizen photo")[:500],sid,h))
            if not body:return "Photo saved. Describe the issue and the nearest landmark.",None
    if not body:return "Describe the issue in your language. For immediate danger call 112.",None
    if session["state"]=="confirm" and body.casefold().startswith("detail "):
        body=(session["draft"]+"\n"+body[7:].strip())[:4000]
    result=await conversation("whatsapp",who,key,body,sid)
    reply=result["reply"]
    if result["state"]=="confirm":
        with connection() as db:
            draft=db.execute("SELECT draft FROM channel_sessions WHERE handle=?",(h,)).fetchone()[0]
            loc=db.execute("SELECT location FROM channel_context WHERE handle=?",(h,)).fetchone()
        label=loc[0] if loc and loc[0] else ""
        decision=(await assess(draft,None,label)).decision
        question=next_question(Intake(request_id=uuid4(),text=draft,location=label),decision.model_dump())
        hi=decision.language in {"hi","awa","bho"}
        reply=("तत्काल खतरे में 112 पर कॉल करें। " if hi else "For immediate danger call 112. ")+decision.summary[:500]
        if question:reply+=" "+question["text"]
        reply+=(" जवाब जोड़ने के लिए DETAIL लिखकर जवाब भेजें, या दर्ज करने के लिए हाँ लिखें।" if hi else " Reply DETAIL followed by your answer, or YES to register.")
        with connection(True) as db:db.execute("UPDATE wa_subscriptions SET language=? WHERE handle=?",("hi" if hi else "en",h))
    return reply,result.get("case_id")

async def process_one(client):
    now=time.time()
    with connection(True) as db:
        row=db.execute("""SELECT i.*,s.address_cipher FROM wa_inbound i JOIN wa_subscriptions s USING(handle)
            WHERE i.state IN ('queued','working') AND i.next_at<=? AND NOT EXISTS(SELECT 1 FROM wa_inbound earlier
            WHERE earlier.handle=i.handle AND earlier.rowid<i.rowid AND earlier.state IN ('queued','working')) ORDER BY i.rowid LIMIT 1""",(now,)).fetchone()
        if not row:return False
        db.execute("UPDATE wa_inbound SET state='working',attempts=attempts+1,next_at=? WHERE sid=?",(now+180,row["sid"]))
    try:reply,cid=await turn(client,row,vault().decrypt(row["address_cipher"]).decode())
    except (ValueError,HTTPException,httpx.HTTPError):
        if row["attempts"]<2:return True
        reply,cid="We could not process this message. Please resend as text. For immediate danger call 112.",None
    with connection(True) as db:
        db.execute("INSERT OR IGNORE INTO wa_jobs(handle,case_id,event,dedup,created,reply_cipher) VALUES(?,?,'reply',?,?,?)",
                   (row["handle"],cid or "",row["sid"],now,vault().encrypt(reply.encode())))
        db.execute("UPDATE wa_inbound SET state='done',payload='' WHERE sid=?",(row["sid"],))
    return True

async def send_one(client):
    now=time.time()
    with connection(True) as db:
        # A transport timeout after provider receipt has unknown delivery. Reconcile using its signed callback.
        db.execute("UPDATE wa_jobs SET state='unknown' WHERE state='sending' AND next_at<=?",(now,))
        row=db.execute("SELECT j.*,s.address_cipher,s.opted_in,s.last_inbound,s.language FROM wa_jobs j JOIN wa_subscriptions s USING(handle) WHERE state='queued' AND next_at<=? ORDER BY j.id LIMIT 1",(now,)).fetchone()
        if not row:return False
        lease=uuid4().hex
        db.execute("UPDATE wa_jobs SET state='sending',lease=?,attempts=attempts+1,next_at=? WHERE id=?",(lease,now+90,row["id"]))
    event=row["event"];cid=row["case_id"];sid=None
    form={"From":os.environ["TWILIO_WHATSAPP_FROM"],"To":vault().decrypt(row["address_cipher"]).decode(),
          "StatusCallback":origin()+BASE+"/delivery?job="+str(row["id"])+"&ref="+lease}
    if event!="reply" and not row["opted_in"]:state="opted_out"
    elif now-row["last_inbound"]<86400:
        if event=="reply":form["Body"]=vault().decrypt(row["reply_cipher"]).decode()
        else:form["Body"]=(f"आपकी शिकायत {cid} पर नया अपडेट उपलब्ध है। स्थिति के लिए STATUS लिखें।" if row["language"]=="hi" else f"TRIVENI case {cid}: {event.replace('_',' ')}. Send STATUS for your case.")
        state="ready"
    else:
        template=os.getenv("TWILIO_WHATSAPP_REMINDER_TEMPLATE_SID" if event=="overdue_review" else "TWILIO_WHATSAPP_UPDATE_TEMPLATE_SID","")
        state="template_unavailable"
        if event!="reply" and re.fullmatch(r"HX[0-9a-fA-F]{32}",template):
            form.update(ContentSid=template,ContentVariables=json.dumps({"1":cid}));state="ready"
    if state=="ready":
        account=os.environ["TWILIO_ACCOUNT_SID"]
        try:
            res=await client.post(f"https://api.twilio.com/2010-04-01/Accounts/{account}/Messages.json",data=form,auth=(account,os.environ["TWILIO_AUTH_TOKEN"]))
            if res.status_code==429 and row["attempts"]<3:state="queued"
            elif res.is_success:sid=res.json()["sid"];state="accepted"
            else:state="failed"
        except (httpx.HTTPError,KeyError,ValueError):state="unknown"
    with connection(True) as db:
        changed=db.execute("UPDATE wa_jobs SET state=?,sid=coalesce(sid,?),next_at=?,reply_cipher=CASE WHEN ?='queued' THEN reply_cipher ELSE NULL END WHERE id=? AND state='sending' AND lease=?",(state,sid,now+30*2**row["attempts"],state,row["id"],lease)).rowcount
        if cid and changed:audit(db,cid,"whatsapp_delivery","system",decision=state,evidence_refs=["wa:"+str(row["id"])])
    return True

@router.post("/delivery")
async def callback(request:Request,job:int,ref:str):
    form=await signed(request);sid=form.get("MessageSid","");state=form.get("MessageStatus","")
    if state not in STATES or not re.fullmatch(r"(SM|MM)[0-9a-fA-F]{32}",sid):raise HTTPException(422,"Invalid delivery status.")
    with connection(True) as db:
        row=db.execute("SELECT * FROM wa_jobs WHERE id=? AND lease=?",(job,ref)).fetchone()
        if not row or (row["sid"] and row["sid"]!=sid):raise HTTPException(404,"Unknown delivery.")
        old=row["state"]
        new="accepted" if state=="queued" else "provider_sending" if state=="sending" else state
        if old!=new and old not in {"read","failed","undelivered"} and (old in {"unknown","sending"} or STATES[state]>=(2 if old=="provider_sending" else STATES.get(old,0))) and not(old=="delivered" and state!="read"):
            # Provider 'queued' is an acceptance state; it must never re-enter the local send queue.
            db.execute("UPDATE wa_jobs SET sid=?,state=?,reply_cipher=NULL WHERE id=?",(sid,new,job))
            if row["case_id"]:audit(db,row["case_id"],"whatsapp_delivery","system",decision=new,evidence_refs=["wa:"+str(job)])
    return Response(status_code=204)

async def drain():
    if mode()=="unconfigured":return
    async with httpx.AsyncClient(timeout=9,follow_redirects=False) as client:
        for _ in range(5):
            received=await process_one(client);sent=await send_one(client)
            if not received and not sent:break

