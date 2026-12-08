"""Optional API-based semantic reranking of evidence-qualified duplicate candidates."""
import asyncio
import math
import os
import httpx
from urllib.parse import urlsplit
from .provider_guard import observed,unavailable

async def similarities(text,peers):
    model=os.getenv("TRIVENI_EMBEDDING_MODEL","").strip()
    if not peers or not model:return {},None
    url=os.getenv("TRIVENI_EMBEDDING_BASE_URL","").strip() or "https://api.openai.com/v1"
    key=os.getenv("TRIVENI_EMBEDDING_API_KEY") or (os.getenv("OPENAI_API_KEY") if url=="https://api.openai.com/v1" else None)
    if not key or urlsplit(url).scheme!="https":return {},"unconfigured"
    if unavailable((url,model)):return {},"circuit_open"
    try:
        async with httpx.AsyncClient(timeout=4,follow_redirects=False) as client:
            r=await asyncio.wait_for(client.post(url.rstrip("/")+"/embeddings",headers={"Authorization":"Bearer "+key},
                 json={"model":model,"input":[text,*peers.values()]}),timeout=5)
            r.raise_for_status()
        items=sorted(r.json()["data"],key=lambda e:e["index"])
        if [e["index"] for e in items]!=list(range(len(peers)+1)):raise ValueError()
        vectors=[v["embedding"] for v in items]
        base=vectors[0]
        if not base or len(base)>8192 or any(len(v)!=len(base) or not all(type(x) in (int,float) and math.isfinite(x) for x in v) for v in vectors):raise ValueError()
        scores={k:round(sum(a*b for a,b in zip(base,v))/(math.hypot(*base)*math.hypot(*v)),4) for k,v in zip(peers,vectors[1:])}
        observed((url,model),False)
        return scores,"provider"
    except (httpx.HTTPError,TimeoutError,KeyError,TypeError,ValueError,IndexError,ZeroDivisionError):
        observed((url,model),True)
        return {},"unavailable"
