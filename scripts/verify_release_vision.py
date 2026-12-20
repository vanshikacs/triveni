"""Exercise real photo intake with previously unused public photos in a disposable database."""
import argparse
import asyncio
import base64
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import tempfile
from urllib.parse import quote
from uuid import uuid4

from dotenv import dotenv_values
import httpx
from PIL import Image, ImageOps

PHOTOS = {
    "road": "Potholes_in_Bengaluru_road.jpg",
    "sanitation": "Garbage_Disposal_Hyderabad_2005.jpg",
    "water": "Leak_in_rusted_pipe_bottom_view.jpg",
    "other": "Green_apple_01.jpg",
}

async def fetch(folder):
    folder.mkdir(parents=True,exist_ok=True)
    async with httpx.AsyncClient(timeout=40,follow_redirects=True,headers={"User-Agent":"TRIVENI-AI-ReleaseCheck/1.1 (https://triveni-production.up.railway.app/; government-pilot evaluation) httpx"}) as client:
        for expected,name in PHOTOS.items():
            target=folder/(expected+".jpg")
            # Commons uses the filename MD5 as a public storage path, independent of image content.
            prefix=hashlib.md5(name.encode(),usedforsecurity=False).hexdigest()
            url=f"https://upload.wikimedia.org/wikipedia/commons/{prefix[0]}/{prefix[:2]}/{quote(name)}"
            try:
                response=await client.get(url)
                response.raise_for_status()
                with Image.open(BytesIO(response.content)) as im:
                    clean=ImageOps.exif_transpose(im).convert("RGB")
                    clean.thumbnail((960,960))
                    buf=BytesIO()
                    clean.save(buf,format="JPEG",quality=85)
            except (httpx.HTTPError,OSError) as exc:
                print(expected,"download failed",type(exc).__name__)
                continue
            target.write_bytes(buf.getvalue())
            print(expected,"ready",len(buf.getvalue()))

async def verify(output,folder,provider):
    from server import cases
    from server.model import settings
    if provider=="openai":
        env=dotenv_values(".env")
        for key in ("OPENAI_API_KEY","OPENAI_MODEL","TRIVENI_LLM_MODEL","TRIVENI_LLM_FORMAT"):
            if env.get(key):os.environ.setdefault(key,env[key])
    else:
        for key in ("OPENAI_API_KEY","TRIVENI_LLM_API_KEY","ANTHROPIC_API_KEY"):
            os.environ.pop(key,None)
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    base,key,model=settings()
    if provider=="openai" and (base.rstrip("/")!="https://api.openai.com/v1" or not key):
        raise SystemExit("This live check needs the team's configured OpenAI API account at its official endpoint.")
    results=[]
    with tempfile.TemporaryDirectory() as database:
        os.environ.update(TRIVENI_DATA_DB=str(Path(database)/"assessment.sqlite3"),TRIVENI_VISION_ENABLED="1",
                          TRIVENI_DESK_ACCOUNTS="{}",TRIVENI_EMBEDDING_MODEL="",TRIVENI_WEB_PUSH_ENABLED="0",TRIVENI_VISION_PROVIDER=provider)
        cases.initialize()
        for expected,name in PHOTOS.items():
            item={"expected":expected,"source":"https://commons.wikimedia.org/wiki/File:"+quote(name)}
            results.append(item)
            image=(folder/(expected+".jpg")).read_bytes()
            item["input_sha256"]=hashlib.sha256(image).hexdigest()
            token=secrets.token_urlsafe(40)
            body=cases.MediaIntake(request_id=uuid4(),text="Please review the attached photograph.",
                    location_id="municipal_corporation-249234",photo=base64.b64encode(image).decode())
            receipt=cases.receive(body,token,channel="web")
            result=await cases.process(receipt["id"],token,"")
            with cases.connection() as db:
                row=db.execute("SELECT state,model,observations FROM photo_assessments WHERE case_id=?",(receipt["id"],)).fetchone()
            d=result["current"]
            item.update(state=row["state"],model=row["model"],observations=json.loads(row["observations"]),
                attempts=result["run_info"]["attempts"],fallback=result["run_info"]["fallback"],provider_error_code=result["run_info"].get("provider_error_code"),category=d["category"],urgency=d["urgency"],
                department=d["suggested_department"],summary=d["summary"],evidence=d["evidence"],uncertainty=d["uncertainty"],
                missing_information=d["missing_information"],next_action=result["run_info"]["next_action"])
            item["category_matches"]=row["state"]=="provider_observed" and d["category"]==expected
    report={"checked_utc":datetime.now(timezone.utc).isoformat(),"provider":provider,"requested_model":model if provider=="openai" else "Salesforce/blip-image-captioning-base","neutral_caption":True,
            "jurisdiction":"Lucknow routing exercise only; photographs are external samples.","samples":results}
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    for r in results:print(r["expected"],r.get("state",r.get("image_error")),r.get("fallback"),r.get("category_matches"))
    return all(r.get("category_matches") for r in results)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photos",type=Path,required=True)
    parser.add_argument("--download-only",action="store_true")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--provider",choices=("openai","blip_local"),default="blip_local")
    args=parser.parse_args()
    if args.download_only:
        asyncio.run(fetch(args.photos))
        raise SystemExit(0 if all((args.photos/(k+".jpg")).is_file() for k in PHOTOS) else 1)
    if not args.output:parser.error("--output is required for inference")
    raise SystemExit(0 if asyncio.run(verify(args.output,args.photos,args.provider)) else 1)
