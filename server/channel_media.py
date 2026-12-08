"""Handle a provider-authenticated WhatsApp attachment in the reporter's conversation."""
import base64
import hashlib
import json
import time
from urllib.parse import urlsplit
from uuid import UUID
from fastapi import HTTPException
from .cases import connection
from .operations import clean_photo, Evidence, upload
from pydantic import BaseModel, Field

class SharedLocation(BaseModel):
    lat:float=Field(ge=-90,le=90)
    lon:float=Field(ge=-180,le=180)
from .janvaani import sign, conversation, transcribe_bytes

async def synthesize(client,text):
    import os
    key=os.getenv("TRIVENI_TTS_API_KEY","")
    if not key:return None
    speech=await client.post("https://api.openai.com/v1/audio/speech",headers={"Authorization":"Bearer "+key},
        json={"model":os.getenv("TRIVENI_TTS_MODEL") or "tts-1","voice":os.getenv("TRIVENI_TTS_VOICE") or "alloy","input":text[:2400],"response_format":"mp3"})
    if not speech.is_success or not speech.headers.get("content-type","").startswith("audio/") or len(speech.content)>2_000_000:return None
    return speech.content

async def spoken_receipt(client,version,phone,token,reply):
    """Generate a provider voice reply only after the sender requests audio."""
    content=await synthesize(client,reply[:600])
    if not content:return None
    saved=await client.post(f"https://graph.facebook.com/{version}/{phone}/media",headers={"Authorization":"Bearer "+token},
        data={"messaging_product":"whatsapp","type":"audio/mpeg"},files={"file":("receipt.mp3",content,"audio/mpeg")})
    return saved.json().get("id") if saved.is_success else None

async def media_bytes(client,version,token,mid):
    if not mid.isdigit():raise HTTPException(422,"Invalid provider media reference.")
    auth={"Authorization":"Bearer "+token}
    meta=await client.get(f"https://graph.facebook.com/{version}/{mid}",headers=auth)
    if not meta.is_success:raise HTTPException(503,"Media provider unavailable.")
    obj=meta.json()
    target=urlsplit(obj.get("url",""))
    if target.scheme!="https" or target.hostname not in {"lookaside.fbsbx.com","lookaside.facebook.com"}:
        raise HTTPException(422,"Unsupported media host.")
    if int(obj.get("file_size",0))>2_000_000:raise HTTPException(413,"Media exceeds two MB.")
    async with client.stream("GET",target.geturl(),headers=auth) as response:
        if not response.is_success:raise HTTPException(503,"Media download unavailable.")
        content=bytearray()
        async for chunk in response.aiter_bytes(65536):
            content.extend(chunk)
            if len(content)>2_000_000:raise HTTPException(413,"Media exceeds two MB.")
    return bytes(content),obj.get("mime_type","")

async def incoming_media(client,version,token,key,m):
    who=m["from"]; handle=sign(key,"whatsapp/"+who);kind=m["type"]
    with connection(True) as db:
        db.execute("INSERT OR IGNORE INTO channel_sessions(handle,channel,state,updated) VALUES(?,'whatsapp','new',?)",(handle,time.time()))
        old=db.execute("SELECT reply FROM channel_events WHERE handle=? AND event_id=?",(handle,m["id"])).fetchone()
        if old:return json.loads(old[0])
        db.execute("INSERT OR IGNORE INTO channel_context(handle) VALUES(?)",(handle,))
        session=db.execute("SELECT * FROM channel_sessions WHERE handle=?",(handle,)).fetchone()
    if kind=="location":
        coords=SharedLocation(lat=m[kind]["latitude"],lon=m[kind]["longitude"])
        with connection(True) as db:db.execute("UPDATE channel_context SET location=? WHERE handle=?",(f"GPS {coords.lat}, {coords.lon}",handle))
        message="Location received. Describe the issue, or send 1 to confirm a pending report."
    else:
        raw,mime=await media_bytes(client,version,token,m[kind]["id"])
        if kind=="audio":return await conversation("whatsapp",who,key,(await transcribe_bytes(raw,mime))["text"],m["id"])
        encoded=base64.b64encode(raw).decode()
        photo=clean_photo(encoded)
        caption=(m[kind].get("caption") or "Citizen-submitted channel photo")[:500]
        if session["state"]=="registered" and session["case_id"]:
            upload(session["case_id"],Evidence(upload_id=str(UUID(bytes=hashlib.sha256(m["id"].encode()).digest()[:16])),caption=caption,image=encoded),"",sign(key,"owner/"+handle))
            message="Photo saved to "+session["case_id"]+"."
        else:
            with connection(True) as db:db.execute("UPDATE channel_context SET pending_photo=?,caption=?,media_id=? WHERE handle=?",(photo,caption,m["id"],handle))
            if m[kind].get("caption"):return await conversation("whatsapp",who,key,caption,m["id"])
            message="Photo received. Describe the problem and landmark to register the report."
    reply={"reply":message}
    with connection(True) as db:db.execute("INSERT OR IGNORE INTO channel_events VALUES(?,?,?)",(handle,m["id"],json.dumps(reply)))
    return reply
