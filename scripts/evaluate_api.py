"""Exercise both frozen splits through the production ASGI HTTP interface in disposable databases."""
import argparse
import hashlib
import json
import math
import os
import secrets
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from dotenv import load_dotenv
from server.datasets import ROOT,DATA
from server.main import app
from server.model import settings

def evaluate(file,live):
    rows=[json.loads(line) for line in file.read_text(encoding="utf8").splitlines()]
    detail=[]
    prior={}
    proposed=matched=eligible_pairs=false_merges=0
    with TemporaryDirectory() as tmp:
        staff=secrets.token_urlsafe(32)
        env=dict(TRIVENI_DATA_DB=str(Path(tmp)/"assessment.sqlite3"),TRIVENI_DESK_ACCOUNTS="{}",TRIVENI_OFFICER_TOKEN=staff,TRIVENI_DEMO_MODE="0")
        if not live:env.update(OPENAI_API_KEY="",TRIVENI_LLM_API_KEY="",ANTHROPIC_API_KEY="")
        with patch.dict(os.environ,env),TestClient(app) as client:
            for row in rows:
                h={"X-Case-Token":secrets.token_urlsafe(32)}
                start=perf_counter()
                result=client.post("/api/cases",headers=h,json=dict(request_id=str(uuid4()),text=row["text"],location_id=row["location_id"]))
                result.raise_for_status()
                receipt=client.get("/api/cases/"+result.json()["id"],headers=h)
                receipt.raise_for_status()
                ms=round((perf_counter()-start)*1000,2)
                record=receipt.json()
                d,run,gold=record["current"],record["run_info"],row["expected"]
                queue=client.get("/api/officer/cases",headers={"Authorization":"Bearer "+staff})
                queue.raise_for_status()
                case=next(c for c in queue.json() if c["id"]==record["id"])
                related={c["evidence_ref"].removeprefix("report:") for c in case["candidates"]}
                group=gold["incident_id"]
                expected={k for k,(g,iid) in prior.items() if group and g==group}
                eligible_pairs+=len(expected)
                matched+=len(expected & related)
                proposed+=len(related)
                false_merges+=sum(iid==case["incident_id"] and (not group or group!=g) for g,iid in prior.values())
                prior[case["id"]]=(group,case["incident_id"])
                detail.append(dict(id=row["id"],language=row["language"],category_correct=d["category"]==gold["category"],
                    language_correct=d["language"]==row["language"],urgency_correct=d["urgency"]==gold["urgency"],
                    location_correct=d["location"]==row["location_id"],evidence_grounded=all(q in row["text"] for q in d["evidence"]),
                    emergency=bool(gold["emergency_indicators"]),p1=d["urgency"]=="P1",issued=bool(d["suggested_department"]),
                    route_correct=d["suggested_department"] in gold["department_ids"],missing_fields=d["missing_information"],
                    fallback=run["fallback"],review=record["stage"]!="recommended",latency_ms=ms,
                    estimated_inference_cost_usd=run["estimated_cost_usd"]))
    def metrics(items):
        n=len(items)
        count=lambda key:sum(r[key] for r in items)
        times=sorted(r["latency_ms"] for r in items)
        misses=[r["id"] for r in items if r["emergency"] and not r["p1"]]
        return dict(n=n,correct=count("category_correct"),classification_accuracy=count("category_correct")/n,
                    emergencies=count("emergency"),emergency_recall=1-len(misses)/count("emergency") if count("emergency") else None,
                    missed_emergencies=misses,false_alarms=[r["id"] for r in items if r["p1"] and not r["emergency"]],
                    issued=count("issued"),routing_precision=count("route_correct")/count("issued") if count("issued") else None,
                    abstained=n-count("issued"),manual_review=count("review"),grounded=count("evidence_grounded"),
                    correct_language=count("language_correct"),correct_urgency=count("urgency_correct"),correct_location=count("location_correct"),
                    p50_ms=times[math.ceil(.5*n)-1],p95_ms=times[math.ceil(.95*n)-1],
                    fallback_reasons=dict(Counter(r["fallback"] or "none" for r in items)),
                    estimated_cost_usd=sum(r["estimated_inference_cost_usd"] for r in items) if all(r["estimated_inference_cost_usd"] is not None for r in items) else None)
    return dict(input_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),overall=metrics(detail),
        links=dict(positive_pairs=eligible_pairs,proposed_pairs=proposed,matched_pairs=matched,false_merges=false_merges),
        by_language={
        lang:metrics([r for r in detail if r["language"]==lang]) for lang in sorted({r["language"] for r in detail})},observations=detail)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="Send synthetic observations to the configured provider")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.live:
        load_dotenv(ROOT/".env",override=False)
        if not settings()[1]:parser.error("Set TRIVENI_LLM_API_KEY before using --live.")
    report={name:evaluate(file,args.live) for name,file in (("regression",DATA/"evaluation.jsonl"),("blind",ROOT/"tests/assessment/blind.jsonl"))}
    report["mode"]="configured_provider" if args.live else "limited_rules_fallback"
    args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    for name in ("regression","blind"):print(name,json.dumps(report[name]["overall"]))
