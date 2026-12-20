"""Citizen-reported provenance and optional original evidence saved with the receipt."""
import base64
import hashlib
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["text","dictation","recording"] = "text"
    location_source: Literal["unspecified","manual","map_pin","device_confirmed"] = "unspecified"
    original_transcript: str | None = Field(default=None,max_length=4000)

class Recording(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mime: Literal["audio/webm","audio/mp4","audio/ogg","audio/wav","audio/mpeg"]
    content: str = Field(min_length=8,max_length=2796204)

def valid_audio(data,mime):
    signatures={"audio/webm":data[:4]==bytes.fromhex("1a45dfa3"),"audio/mp4":data[4:8]==b"ftyp",
                "audio/ogg":data.startswith(b"OggS"),"audio/wav":data.startswith(b"RIFF") and data[8:12]==b"WAVE",
                "audio/mpeg":data.startswith(b"ID3") or len(data)>=2 and data[0]==255 and data[1]&224==224}
    return signatures.get(mime,False)

def prepare_media(body):
    from .operations import clean_photo
    recording=getattr(body,"recording",None)
    audio=None
    if recording:
        try:
            audio=base64.b64decode(recording.content,validate=True)
        except ValueError as exc:
            raise HTTPException(422,"Invalid audio attachment.") from exc
        if len(audio)>2*1024*1024 or not valid_audio(audio,recording.mime):
            raise HTTPException(422,"Choose a supported audio recording up to 2 MiB.")
    return clean_photo(getattr(body,"photo",None),max_bytes=12*1024*1024,max_pixels=32_000_000),audio

def fingerprint(body,channel):
    fields=body.model_dump_json(include={"preferred_language","source","photo","recording"},exclude_none=True)
    consent=":local" if getattr(body,"share_local_issue",False) else ""
    return hashlib.sha256((channel+fields+consent).encode()).hexdigest()

def save_source(db,cid,body,channel,photo,audio,signature):
    from .operations import event, Evidence, save_evidence
    from .cases import audit
    source=getattr(body,"source",None) or Source()
    eid=None
    if photo:
        evidence=save_evidence(db,cid,"citizen",Evidence(upload_id=body.request_id,caption="Citizen-submitted intake photo"),photo)
        original=base64.b64decode(body.photo,validate=True)
        db.execute("INSERT INTO intake_photos VALUES(?,?,?,?,?)",
                   (cid,evidence["id"],"image/png" if original.startswith(b"\x89PNG") else "image/jpeg",
                    original,hashlib.sha256(original).hexdigest()))
    if audio:
        eid=event(db,cid,"citizen","message","Original recording attached by the citizen.")
        db.execute("INSERT INTO communication_media VALUES(?,?,?)",(eid,body.recording.mime,audio))
        db.execute("""INSERT INTO communication_posts(event_id,incident_id,channel,state,author_desk)
            SELECT ?,incident_id,'private','recorded','citizen' FROM triage_cases WHERE id=?""",(eid,cid))
        audit(db,cid,"intake_recording_saved","citizen",evidence_refs=[f"event:{eid}"])
    db.execute("INSERT INTO intake_sources VALUES(?,?,?,?,?,?,?,?)",
               (cid,channel,source.method if channel in {"web","api"} else "channel",body.preferred_language,
                source.location_source,source.original_transcript,eid,signature))
