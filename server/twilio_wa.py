"""Signed Twilio WhatsApp adapter over the shared JanVaani conversation and incident store."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4
import httpx
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response, Header
from .cases import audit, connection, digest
from .janvaani import YES, conversation, provider_secret, sign, transcribe_bytes
from .operations import clean_photo, upload, Evidence
from .model import assess
from .clarifications import next_question
from .cases import Intake, owner, row_for
from .operations import Form
from twilio.request_validator import RequestValidator
from starlette.datastructures import FormData
from .whatsapp_config import configured_sender, mode, origin
from . import wa_lifecycle
from .cases import scoped, staff
from pydantic import Field

router=APIRouter(prefix="/api/janvaani/twilio")
BASE="/api/janvaani/twilio"
STATES={"accepted":1,"queued":1,"sending":2,"sent":3,"delivered":4,"read":5,"failed":4,"undelivered":4}


def vault():
    return Fernet(base64.urlsafe_b64encode(hmac.digest(provider_secret().encode(),b"twilio-channel-storage","sha256")))

@router.get("/status")
def configuration():
    status=mode()
    voice=os.getenv("TRIVENI_VOICE_INBOUND_NUMBER","")
    voice_ready=(os.getenv("TWILIO_AUTH_TOKEN") and len(os.getenv("TRIVENI_CHANNEL_SECRET",""))>=32
                 and os.getenv("TRIVENI_TWILIO_WEBHOOK_URL","").startswith("https://") and re.fullmatch(r"\+[1-9]\d{6,14}",voice))
    return {"mode":status,"open_url":"https://wa.me/"+configured_sender().split("+")[1] if status!="unconfigured" else None,
            "join_instruction":os.getenv("TRIVENI_WHATSAPP_SANDBOX_JOIN") if status=="sandbox" else None,
            "telephone":voice if voice_ready else None}

def pairing(db,cid,purpose,handle=None):
    db.execute("DELETE FROM wa_pairing WHERE expires<=? OR (case_id=? AND purpose=?)",(time.time(),cid,purpose))
    code=secrets.token_urlsafe(18)
    db.execute("INSERT INTO wa_pairing VALUES(?,?,?,?,?)",(digest(code),cid,purpose,handle,time.time()+600))
    return code

class LinkRequest(Form):
    number:str=Field(default="",max_length=40)
    consent:bool=False

@router.post("/cases/{cid}/link")
def start_link(cid:str,body:LinkRequest|None=None,x_case_token:str=Header(default="")):
    with connection(True) as db:
        owner(row_for(db,cid),x_case_token)
        if mode()=="unconfigured":raise HTTPException(503,"WhatsApp is unconfigured.")
        expected=None
        if body and (body.number or body.consent):
            number=re.sub(r"[ ()-]","",body.number)
            if re.fullmatch(r"[6-9][0-9]{9}",number):
                number="+91"+number
            if not re.fullmatch(r"\+[1-9][0-9]{6,14}",number) or not body.consent:
                raise HTTPException(422,"Enter an Indian mobile or international +country-code number and give consent.")
            expected=sign(provider_secret(),"whatsapp/twilio/whatsapp:"+number)
        return {"code":pairing(db,cid,"link",expected)}

@router.get("/cases/{cid}/preferences")
def preferences(cid:str,x_case_token:str=Header(default="")):
    with connection() as db:
        owner(row_for(db,cid),x_case_token)
        row=db.execute("SELECT enabled,opted_in FROM wa_case_links JOIN wa_subscriptions USING(handle) WHERE case_id=?",(cid,)).fetchone()
        updates=wa_lifecycle.delivery_history(db,cid,mode()!="unconfigured")
        return {"linked":bool(row),"enabled":bool(row and row[0] and row[1]),"updates":updates,"channel":configuration()}

@router.get("/officer/cases/{cid}/deliveries")
def officer_deliveries(cid:str,authorization:str=Header(default="")):
    with connection() as db:
        scoped(staff(authorization),row_for(db,cid))
        return wa_lifecycle.delivery_history(db,cid,mode()!="unconfigured")

class Preference(Form):
    enabled:bool

@router.post("/cases/{cid}/preferences")
def change_preference(cid:str,body:Preference,x_case_token:str=Header(default="")):
    with connection(True) as db:
        owner(row_for(db,cid),x_case_token)
        row=db.execute("SELECT handle FROM wa_case_links WHERE case_id=?",(cid,)).fetchone()
        if not row:raise HTTPException(409,"Verify your WhatsApp number first.")
        db.execute("UPDATE wa_case_links SET enabled=? WHERE case_id=?",(body.enabled,cid))
        if body.enabled:db.execute("UPDATE wa_subscriptions SET opted_in=1 WHERE handle=?",(row[0],))
        if body.enabled:
            subscription_started(db,cid)
        else:
            cancel_pending(db,row[0],cid)
        return {"linked":True,"enabled":body.enabled}

class WebCode(Form):
    code:str

@router.post("/claim")
def claim(body:WebCode):
    with connection(True) as db:
        row=db.execute("SELECT * FROM wa_pairing WHERE code_hash=? AND purpose='web' AND expires>?",(digest(body.code),time.time())).fetchone()
        if not row:raise HTTPException(403,"Invalid or expired receipt code.")
        case=row_for(db,row["case_id"])
        token=sign(provider_secret(),"owner/"+row["handle"])
        owner(case,token)
        db.execute("DELETE FROM wa_pairing WHERE code_hash=?",(row["code_hash"],))
        web_token=sign(provider_secret(),"web-receipt/"+case["id"]+"/"+row["handle"])
        db.execute("INSERT INTO wa_case_sources(case_id,original,web_hash) VALUES(?,?,?) ON CONFLICT(case_id) DO UPDATE SET web_hash=excluded.web_hash",(case["id"],case["text"],digest(web_token)))
        return {"request_id":case["receipt"],"token":web_token}

async def signed(request):
    if mode()=="unconfigured":raise HTTPException(503,"WhatsApp sender is unconfigured.")
    raw=await request.body()
    if len(raw)>16000:raise HTTPException(413,"Message form is too large.")
    try:values=parse_qs(raw.decode("utf8",errors="replace"),keep_blank_values=True,max_num_fields=90)
    except ValueError:raise HTTPException(422,"Invalid provider form.")
    url=origin()+request.url.path
    if request.url.query:url+="?"+request.url.query
    params=FormData([(k,v) for k,items in values.items() for v in items])
    if not RequestValidator(os.environ["TWILIO_AUTH_TOKEN"]).validate(url,params,request.headers.get("X-Twilio-Signature","")):
        raise HTTPException(403,"Invalid provider signature.")
    form={k:v[0] for k,v in values.items()}
    if form.get("AccountSid")!=os.environ["TWILIO_ACCOUNT_SID"]:raise HTTPException(403,"Unknown provider account.")
    return form

@router.post("/inbound")
async def inbound(request:Request):
    form=await signed(request);sender=form.get("From","");sid=form.get("MessageSid","")
    if form.get("To")!=configured_sender() or not re.fullmatch(r"whatsapp:\+[1-9]\d{6,14}",sender) or not re.fullmatch(r"(SM|MM)[0-9a-fA-F]{32}",sid):
        raise HTTPException(422,"Sender or message identity unavailable.")
    handle=sign(provider_secret(),"whatsapp/twilio/"+sender);now=time.time()
    fields={k:form[k] for k in ("Body","Latitude","Longitude","MediaUrl0","MediaContentType0") if k in form}
    with connection(True) as db:
        job=db.execute("INSERT OR IGNORE INTO wa_inbound(sid,handle,received,payload) VALUES(?,?,?,?)",(sid,handle,now,vault().encrypt(json.dumps(fields).encode())))
        if job.rowcount:
            db.execute("INSERT INTO wa_subscriptions(handle,address_cipher,last_inbound) VALUES(?,?,?) ON CONFLICT(handle) DO UPDATE SET last_inbound=excluded.last_inbound",
                       (handle,vault().encrypt(sender.encode()),now))
            if form.get("Body","").strip().casefold() in {"stop","updates off","बंद"}:
                db.execute("""INSERT INTO wa_opt_out VALUES(?,?) ON CONFLICT(handle)
                              DO UPDATE SET received=max(received,excluded.received)""",(handle,now))
                db.execute("DELETE FROM wa_intake_consent WHERE handle=?",(handle,))
                db.execute("UPDATE wa_subscriptions SET opted_in=0 WHERE handle=?",(handle,))
                db.execute("UPDATE wa_case_links SET enabled=0 WHERE handle=?",(handle,))
                cancel_pending(db,handle)
    return Response("<Response/>",media_type="application/xml")

def cancel_pending(db,handle,cid=None):
    db.execute("""UPDATE wa_jobs SET state='opted_out' WHERE handle=? AND event!='reply' AND state='queued'
                  AND (? IS NULL OR case_id=?)""",(handle,cid,cid))

def subscription_started(db,cid):
    from .operations import work
    queue_update(db,cid,"registered","registration/"+cid)
    if work(db,row_for(db,cid)["incident_id"])["status"]=="awaiting_feedback":
        queue_update(db,cid,"feedback_requested","")

def queue_update(db,cid,event,key,fields=None):
    event=wa_lifecycle.milestone(event,fields or {})
    if not event:return
    if event=="registered":
        key="registration/"+cid
    if event in {"resolution_submitted","complaint_closed"}:
        db.execute("UPDATE wa_jobs SET state='superseded' WHERE case_id=? AND event IN ('overdue_review','sla_review_reminder','overdue_repair','sla_repair_reminder') AND state='queued'",(cid,))
    if event=="complaint_closed":
        db.execute("UPDATE wa_jobs SET state='superseded' WHERE case_id=? AND event='feedback_requested' AND state='queued'",(cid,))
    if event=="feedback_requested":
        from .operations import work
        row=row_for(db,cid)
        w=work(db,row["incident_id"])
        key=f"feedback/{cid}/{w['incident_id']}/{w['cycle']}"
    recipients=db.execute("""SELECT l.handle FROM wa_case_links l JOIN wa_subscriptions w USING(handle)
        WHERE l.case_id=? AND l.enabled=1 AND w.opted_in=1
        UNION SELECT s.handle FROM channel_sessions s JOIN wa_subscriptions w USING(handle)
        WHERE w.opted_in=1 AND (s.case_id=? OR EXISTS(SELECT 1 FROM channel_events e WHERE e.handle=s.handle
        AND json_extract(e.reply,'$.case_id')=? AND json_extract(e.reply,'$.state')='registered'))
        AND NOT EXISTS(SELECT 1 FROM wa_case_links l WHERE l.case_id=? )""",(cid,cid,cid,cid)).fetchall()
    original=db.execute("SELECT handle FROM wa_jobs WHERE dedup=?",(key,)).fetchone()
    first=original[0] if original else None
    for (handle,) in recipients:
        if first is None:first=handle
        dedup=key if handle==first else key+"/"+handle
        job=db.execute("INSERT OR IGNORE INTO wa_jobs(handle,case_id,event,dedup,created) VALUES(?,?,?,?,?)",(handle,cid,event,dedup,time.time()))
        if job.rowcount and event=="feedback_requested":
            db.execute("INSERT INTO wa_feedback_prompts(job_id,incident_id,cycle) VALUES(?,?,?)",(job.lastrowid,w["incident_id"],w["cycle"]))
    if event=="resolution_submitted":
        audit(db,cid,"feedback_requested","system",evidence_refs=(fields or {}).get("evidence_refs",["report:"+cid]))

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
            if mime.startswith("audio/"):
                valid={"audio/wav":data[:4]==b"RIFF" and data[8:12]==b"WAVE","audio/mp4":data[4:8]==b"ftyp",
                       "audio/ogg":data[:4]==b"OggS","audio/webm":data[:4]==bytes.fromhex("1a45dfa3"),
                       "audio/mpeg":data[:3]==b"ID3" or len(data)>=2 and data[0]==255 and data[1]&224==224}
                if not valid[mime]:raise ValueError("Invalid recording")
            return bytes(data),mime
    raise ValueError("Unavailable media")

async def turn(client,job,address):
    h=job["handle"];sid=job["sid"];key=provider_secret();who="twilio/"+address
    data=json.loads(vault().decrypt(job["payload"]));body=data.get("Body","")[:4000].strip()
    with connection(True) as db:
        db.execute("INSERT OR IGNORE INTO channel_sessions(handle,channel,state,updated) VALUES(?,'whatsapp','new',?)",(h,time.time()))
        db.execute("INSERT OR IGNORE INTO channel_context(handle) VALUES(?)",(h,))
        session=db.execute("SELECT * FROM channel_sessions WHERE handle=?",(h,)).fetchone()
        if body.casefold() in {"new","नई शिकायत"} or (session["state"]=="confirm" and time.time()-session["updated"]>86400):
            db.execute("DELETE FROM wa_questions WHERE handle=?",(h,))
            db.execute("DELETE FROM wa_intake_consent WHERE handle=?",(h,))
        db.execute("INSERT OR IGNORE INTO wa_questions(handle) VALUES(?)",(h,))
        context=db.execute("SELECT * FROM wa_questions WHERE handle=?",(h,)).fetchone()
        if context["reply_sid"]==sid:return context["reply"],session["case_id"]
        def control_reply(text,cid):
            db.execute("INSERT OR IGNORE INTO wa_jobs(handle,case_id,event,dedup,created,reply_cipher) VALUES(?,?,'reply',?,?,?)",
                       (h,cid or "",sid,time.time(),vault().encrypt(text.encode())))
            db.execute("UPDATE wa_inbound SET state='done',payload='' WHERE sid=?",(sid,))
            return text,cid
        later_stop=db.execute("SELECT 1 FROM wa_opt_out WHERE handle=? AND received>=?",(h,job["received"])).fetchone()
        if body.upper().startswith("LINK "):
            code=digest(body[5:].strip())
            link=db.execute("SELECT case_id,handle FROM wa_pairing WHERE code_hash=? AND purpose='link' AND expires>? AND (handle IS NULL OR handle=?)",(code,time.time(),h)).fetchone()
            if not link:return "Invalid or expired verification code.",None
            consent=bool(link["handle"] and not later_stop)
            previous=db.execute("SELECT handle FROM wa_case_links WHERE case_id=?",(link[0],)).fetchone()
            if previous and previous[0]!=h:
                cancel_pending(db,previous[0],link[0])
            db.execute("INSERT INTO wa_case_links VALUES(?,?,?) ON CONFLICT(case_id) DO UPDATE SET handle=excluded.handle,enabled=excluded.enabled",(link[0],h,consent))
            db.execute("DELETE FROM wa_pairing WHERE code_hash=?",(code,))
            if consent:
                db.execute("UPDATE wa_subscriptions SET opted_in=1 WHERE handle=?",(h,))
                subscription_started(db,link[0])
                return control_reply("Number verified. Updates enabled for "+link[0]+". Send STOP to opt out.",link[0])
            return control_reply("Number verified. Enable updates for this receipt on the website.",link[0])
        response=wa_lifecycle.feedback_reply(db,h,body,session["state"]=="confirm" or session["state"].startswith("registering/"))
        if response:return control_reply(*response)
        if body.upper()=="WEB" and session["case_id"]:
            case=row_for(db,session["case_id"])
            if case["owner_hash"]==digest(sign(key,"owner/"+h)):
                return control_reply("Private website receipt code (10 minutes): "+pairing(db,case["id"],"web",h),case["id"])
        query=re.fullmatch(r"(?:status|स्थिति)\s+(TC-[0-9a-f]{32})",body,re.I)
        if query:
            from .operations import work
            cid="TC-"+query[1][3:].lower()
            row=db.execute("SELECT incident_id FROM triage_cases WHERE id=? AND (owner_hash=? OR EXISTS(SELECT 1 FROM wa_case_links WHERE case_id=? AND handle=?))",(cid,digest(sign(key,"owner/"+h)),cid,h)).fetchone()
            if not row:return "This case is unavailable to this WhatsApp sender.",None
            return cid+" · "+work(db,row["incident_id"])["status"].replace("_"," "),cid
        if body.casefold() in {"stop","updates off","बंद"}:
            # The signed webhook applied STOP immediately. A delayed worker must respect later consent.
            return control_reply("WhatsApp updates stopped.",session["case_id"])
        opt_in=re.fullmatch(r"(?:updates on|start updates)(?:\s+(TC-[a-f0-9]{32}))?",body,re.I)
        if opt_in:
            if later_stop:return control_reply("WhatsApp updates remain stopped.",None)
            linked=[r[0] for r in db.execute("SELECT case_id FROM wa_case_links WHERE handle=? ORDER BY case_id",(h,))]
            cid=None
            if opt_in[1]:
                cid="TC-"+opt_in[1][3:].lower()
                if cid not in linked:return control_reply("This receipt is unavailable to this WhatsApp sender.",None)
            elif session["state"]=="confirm":
                cid=None
            elif session["case_id"] in linked:cid=session["case_id"]
            elif len(linked)==1:cid=linked[0]
            elif len(linked)>1:return control_reply("Send UPDATES ON followed by your case ID.",None)
            db.execute("UPDATE wa_subscriptions SET opted_in=1 WHERE handle=?",(h,))
            if cid:
                db.execute("UPDATE wa_case_links SET enabled=1 WHERE handle=? AND case_id=?",(h,cid))
                subscription_started(db,cid)
            else:
                db.execute("INSERT OR IGNORE INTO wa_intake_consent(handle) VALUES(?)",(h,))
                return control_reply("You opted in to updates for the complaint you are registering. Send STOP to cancel.",None)
            return control_reply("WhatsApp updates enabled. Send STOP to turn them off.",cid)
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
    command=body.casefold()
    if session["state"]=="confirm" and time.time()-session["updated"]<=86400 and command not in YES|{"new","नई शिकायत","status","स्थिति","2"}:
        answer=body[7:].strip() if command.startswith("detail ") else body
        answers=json.loads(context["answers"])
        if context["question"] and context["answer_sid"]!=sid and len(answers)<3:
            answers.append({"key":context["question"],"value":answer[:240]})
        with connection(True) as db:
            if context["question"]=="landmark":
                db.execute("UPDATE channel_context SET location=? WHERE handle=?",(answer[:300],h))
            db.execute("UPDATE wa_questions SET answers=?,answer_sid=? WHERE handle=?",(json.dumps(answers,ensure_ascii=False),sid,h))
        body=session["draft"] if context["answer_sid"]==sid and session["draft"].endswith(answer) else (session["draft"]+"\n"+answer)[:4000]
    result=await conversation("whatsapp",who,key,body,sid)
    reply=result["reply"]
    if result["state"]=="confirm":
        with connection() as db:
            draft=db.execute("SELECT draft FROM channel_sessions WHERE handle=?",(h,)).fetchone()[0]
            loc=db.execute("SELECT location FROM channel_context WHERE handle=?",(h,)).fetchone()
        label=loc[0] if loc and loc[0] else ""
        decision=(await assess(draft,None,label)).decision
        with connection() as db:
            answers=json.loads(db.execute("SELECT answers FROM wa_questions WHERE handle=?",(h,)).fetchone()[0])
        question=next_question(Intake(request_id=uuid4(),text=draft,location=label,answers=answers),decision.model_dump())
        hi=decision.language in {"hi","awa","bho"}
        reply=("तत्काल खतरे में 112 पर कॉल करें। " if hi else "For immediate danger call 112. ")+decision.summary[:500]
        if question:reply+=" "+question["text"]
        reply+=(" अपना जवाब भेजें, या दर्ज करने के लिए हाँ लिखें।" if hi else " Reply with your answer (DETAIL is optional), or YES to register.")
        with connection(True) as db:
            db.execute("UPDATE wa_subscriptions SET language=? WHERE handle=?",("hi" if hi else "en",h))
            db.execute("UPDATE wa_questions SET question=?,original=CASE WHEN original='' THEN ? ELSE original END,reply_sid=?,reply=? WHERE handle=?",(question["key"] if question else None,draft,sid,reply,h))
    elif result.get("case_id"):
        with connection() as db:
            language=db.execute("SELECT language FROM wa_subscriptions WHERE handle=?",(h,)).fetchone()[0]
            if language=="hi" and body.casefold() in {"status","स्थिति","2"}:
                from .operations import work
                stage=work(db,row_for(db,result["case_id"])["incident_id"])["status"]
                reply="शिकायत "+result["case_id"]+" · दर्ज स्थिति: "+stage.replace("_"," ")+"."
            elif language=="hi" and body.casefold() in YES:
                reply="आपकी शिकायत दर्ज है। संदर्भ "+result["case_id"]+"। स्थिति के लिए स्थिति लिखें। तत्काल खतरे में 112 पर कॉल करें।"
            if result["state"]=="registered" and body.casefold() in YES:
                case=row_for(db,result["case_id"])
                decision=json.loads(case["current"] or "{}")
                desk=wa_lifecycle.DESKS.get(decision.get("suggested_department"),{}).get("name")
                reply+="\n"+" · ".join(filter(None,[decision.get("category"),decision.get("urgency"),desk]))
                reply+=("\nअपडेट पाने की सहमति के लिए UPDATES ON लिखें। निजी वेबसाइट रसीद के लिए WEB लिखें।" if language=="hi" else
                        "\nSend UPDATES ON to consent to complaint updates. Send WEB for your private website receipt.")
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
        row=db.execute("SELECT j.*,s.address_cipher,(s.opted_in AND NOT EXISTS(SELECT 1 FROM wa_case_links l WHERE l.case_id=j.case_id AND (l.handle!=j.handle OR l.enabled=0))) AS opted_in,s.last_inbound,s.language FROM wa_jobs j JOIN wa_subscriptions s USING(handle) WHERE state='queued' AND next_at<=? ORDER BY j.id LIMIT 1",(now,)).fetchone()
        if not row:return False
        if wa_lifecycle.stale(db,row):
            db.execute("UPDATE wa_jobs SET state='superseded' WHERE id=?",(row["id"],))
            return True
        message=wa_lifecycle.body(db,row) if row["event"]!="reply" else None
        lease=uuid4().hex
        db.execute("UPDATE wa_jobs SET state='sending',lease=?,attempts=attempts+1,next_at=? WHERE id=?",(lease,now+90,row["id"]))
    event=row["event"];cid=row["case_id"];sid=None;error_code=None
    form={"From":configured_sender(),"To":vault().decrypt(row["address_cipher"]).decode(),
          "StatusCallback":origin()+BASE+"/delivery?job="+str(row["id"])+"&ref="+lease}
    if event!="reply" and not row["opted_in"]:state="opted_out"
    elif now-row["last_inbound"]<86400:
        if event=="reply":form["Body"]=vault().decrypt(row["reply_cipher"]).decode()
        else:form["Body"]=message
        state="ready"
    else:
        state="template_unavailable"
        try:
            template=await wa_lifecycle.approved_template(client,mode(),event)
        except (httpx.HTTPError,ValueError):
            template=None
            state="queued" if row["attempts"]<3 else "template_unavailable"
        if template:
            form.update(ContentSid=template,ContentVariables=json.dumps({"1":cid}));state="ready"
    if state=="ready":
        account=os.environ["TWILIO_ACCOUNT_SID"]
        try:
            res=await client.post(f"https://api.twilio.com/2010-04-01/Accounts/{account}/Messages.json",data=form,auth=(account,os.environ["TWILIO_AUTH_TOKEN"]))
            if res.is_success:
                sid=res.json()["sid"];state="accepted"
            else:
                error_code=str(res.status_code)
                if res.status_code==429 and row["attempts"]<3:state="queued"
                elif res.status_code>=500:state="unknown"
                else:state="failed"
        except (httpx.ConnectError,httpx.ConnectTimeout,httpx.PoolTimeout):
            state="queued" if row["attempts"]<3 else "failed"
            error_code="connection_unavailable"
        except (httpx.HTTPError,KeyError,ValueError):state="unknown"
    with connection(True) as db:
        changed=db.execute("UPDATE wa_jobs SET state=?,sid=coalesce(sid,?),next_at=?,reply_cipher=CASE WHEN ?='queued' THEN reply_cipher ELSE NULL END WHERE id=? AND state='sending' AND lease=?",(state,sid,now+30*2**row["attempts"],state,row["id"],lease)).rowcount
        if cid and changed:audit(db,cid,"whatsapp_delivery","system",decision=state,reason=error_code,evidence_refs=["wa:"+str(row["id"])])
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
            if row["case_id"]:
                code=form.get("ErrorCode","")
                audit(db,row["case_id"],"whatsapp_delivery","system",decision=new,reason=code if re.fullmatch(r"[0-9]{3,6}",code) else None,evidence_refs=["wa:"+str(job)])
    return Response(status_code=204)

async def drain():
    if mode()=="unconfigured":return
    async with httpx.AsyncClient(timeout=9,follow_redirects=False) as client:
        for _ in range(5):
            received=await process_one(client);sent=await send_one(client)
            if not received and not sent:break

