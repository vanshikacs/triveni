"""Read an authorized, current complaint or published staff update aloud."""
import os
from hashlib import sha256
import time
from typing import Literal
import httpx
from fastapi import APIRouter, Header, HTTPException, Request, Response
from .cases import connection, row_for
from .communications import participant, thread
from .intelligence import directory, language as detect_language, norm
from .operations import Form, timeline

router = APIRouter(prefix="/api/cases")
Language = Literal["en", "hi"]
NAMES = {"water":"पेयजल", "power":"बिजली", "streetlight":"स्ट्रीट लाइट", "road":"सड़क", "sanitation":"सफाई",
         "education":"विद्यालय", "anganwadi":"आँगनवाड़ी", "police":"पुलिस", "fire":"आग", "health":"चिकित्सा",
         "disaster":"आपदा", "municipal":"नगर सेवा", "other":"अन्य समस्या"}
STAGES = {
    "acknowledged": ("The department acknowledged the complaint. Check the timeline for its next work update.", "विभाग ने शिकायत स्वीकार की है। अगली जानकारी समयरेखा में देखें।"),
    "assigned": ("A team has been assigned. The team can now record progress.", "एक टीम को काम सौंपा गया है। टीम काम की प्रगति दर्ज कर सकती है।"),
    "in_progress": ("Work is in progress. The next repair milestone is completion evidence.", "काम जारी है। अगला चरण मरम्मत का प्रमाण दर्ज करना है।"),
    "clarification_required": ("The officer requested clarification. Reply in Messages.", "अधिकारी ने जानकारी माँगी है। संदेश में जवाब दें।"),
    "awaiting_feedback": ("The department submitted completion evidence. Please confirm the repair or report a remaining issue.", "विभाग ने काम पूरा होने का प्रमाण दिया है। मरम्मत की पुष्टि करें या बची समस्या बताएं।"),
    "verified": ("The repair was verified. You can reopen the complaint if the problem returns.", "मरम्मत की पुष्टि हुई है। समस्या लौटने पर शिकायत दोबारा खोल सकते हैं।"),
    "reopened": ("The complaint has reopened for another review.", "शिकायत दोबारा खुली है। विभाग फिर समीक्षा करेगा।"),
    "intake_verified": ("An officer verified the intake. Assignment is the next step.", "अधिकारी ने शिकायत की जाँच की है। अगला चरण कार्य सौंपना है।"),
    "transferred": ("The case was transferred for departmental review.", "शिकायत विभागीय समीक्षा के लिए भेजी गई है।"),
    "escalated": ("The case was escalated for officer review.", "मामला उच्च स्तर की समीक्षा के लिए भेजा गया है।"),
    "rejected": ("An officer closed the case after review. See the recorded reason in your timeline.", "समीक्षा के बाद अधिकारी ने मामला बंद किया। कारण समयरेखा में देखें।"),
}
DEPARTMENTS = {d["id"]:d["name"] for d in directory()["departments"]}
HI_DESKS={"TRV-water-rural":"ग्रामीण पेयजल", "TRV-water-urban":"शहरी जल", "TRV-power":"विद्युत", "TRV-lighting":"प्रकाश", "TRV-roads":"सड़क", "TRV-health":"स्वास्थ्य", "TRV-police":"पुलिस", "TRV-schools":"विद्यालय", "TRV-sanitation":"स्वच्छता", "TRV-fire":"अग्निशमन", "TRV-disaster":"आपदा प्रबंधन", "TRV-child-services":"बाल सेवाएँ", "TRV-municipal":"नगर सेवा", "TRV-review":"मानव समीक्षा"}

def provider_languages():
    if not os.getenv("TRIVENI_TTS_API_KEY"):
        return set()
    return {lang.strip() for lang in os.getenv("TRIVENI_TTS_LANGUAGES","en").lower().split(",")} & {"en","hi"}

def summary(cid, lang, authorization, token, message_id):
    with connection() as db:
        row=row_for(db,cid)
        actor=participant(db,row,authorization,token)
        official=thread(db,row,actor)["channels"]["official"]
    hi=lang=="hi"
    if message_id:
        item=next((m for m in official if m["id"]==message_id and m["role"]=="Authorized staff"),None)
        if not item:raise HTTPException(404,"Official staff update unavailable.")
        note=item["note"]
        return {"text":note,"language":detect_language(norm(note)),"updated":item["at"]}
    detail=timeline(cid,authorization,token)
    record=detail["case"];decision=record["current"] or {};work=detail["work"]
    category=decision.get("category","other");desk=decision.get("suggested_department")
    state=work["status"]
    children=[c for c in detail["children"] if c["status"]!="withdrawn"]
    pending=sum(c["status"]!="verified" for c in children)
    age=max(0,int((time.time()-record["received"])/3600))
    parts=[f"शिकायत {cid}। विषय {NAMES.get(category,category)}।" if hi else f"Complaint {cid}. Issue: {category}."]
    if desk:
        confirmed=bool(work["assignee"] or work["first_review"]) and not children
        desk_name=HI_DESKS.get(desk,DEPARTMENTS.get(desk,desk)) if hi else DEPARTMENTS.get(desk,desk)
        parts.append((("जिम्मेदार विभाग" if confirmed else "सुझाया गया विभाग")+f" {desk_name}।") if hi else
                     (("Handling desk" if confirmed else "Recommended desk")+f": {desk_name}."))
    else:parts.append("विभाग की पुष्टि बाकी है।" if hi else "The desk is awaiting confirmation.")
    if children:
        parts.append(f"{len(children)} कार्यों में से {pending} की पुष्टि बाकी है।" if hi else f"{pending} of {len(children)} child tickets await verified completion.")
        if not pending:parts.append(STAGES["verified"][hi])
    else:
        parts.append(STAGES.get(state,("The case awaits officer review.","शिकायत अधिकारी की समीक्षा में है।"))[hi])
    if record["safety"] or decision.get("urgency")=="P1":
        parts.append("तत्काल खतरा हो तो 112 पर कॉल करें।" if hi else "For immediate danger, call 112.")
    if age:parts.append(f"शिकायत {age} घंटे पहले दर्ज हुई।" if hi else f"Reported {age} hours ago.")
    latest=next((m for m in reversed(official) if m["role"]=="Authorized staff"),None)
    if latest:parts.append(("नवीनतम विभागीय संदेश, मूल भाषा में: " if hi else "Latest staff update, in its original language: ")+latest["note"][:400])
    return {"text":" ".join(parts),"language":lang,"updated":record["updated_at"]}

class Playback(Form):
    language: Language
    transcript_hash: str | None = None
    message_id: int | None = None

@router.get("/{cid}/spoken-status")
def transcript(cid:str,request:Request,language:Language="en",message_id:int|None=None,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    result=summary(cid,language,authorization,x_case_token,message_id)
    result["transcript_hash"]=sha256(result["text"].encode("utf-8")).hexdigest()
    result["voice_source"]=("provider" if result["language"] in provider_languages() else
                            "local" if result["language"] in getattr(request.app.state,"local_voices",{}) else None)
    return result

@router.post("/{cid}/spoken-status")
async def audio(cid:str,body:Playback,request:Request,authorization:str=Header(default=""),x_case_token:str=Header(default="")):
    data=transcript(cid,request,body.language,body.message_id,authorization,x_case_token)
    if body.transcript_hash is not None and body.transcript_hash!=data["transcript_hash"]:
        raise HTTPException(409,"The record changed. Play the latest summary.")
    if data["voice_source"]=="local":
        from starlette.concurrency import run_in_threadpool
        content=await run_in_threadpool(request.app.state.render_voice,data["text"],data["language"])
        return Response(content,media_type="audio/wav")
    if data["voice_source"]!="provider":raise HTTPException(503,"Server voice unavailable for this language.")
    from .channel_media import synthesize
    try:
        async with httpx.AsyncClient(timeout=12,follow_redirects=False) as client:
            content=await synthesize(client,data["text"])
    except httpx.HTTPError:content=None
    if not content:raise HTTPException(503,"Speech service unavailable. The transcript is available.")
    return Response(content,media_type="audio/mpeg")

