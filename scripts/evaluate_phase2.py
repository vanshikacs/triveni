"""Compare the actual frozen browser baseline with the production Python decision engine."""
import argparse
import asyncio
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import subprocess
from time import perf_counter
from dotenv import load_dotenv

from server.datasets import ROOT, DATA
from server.intelligence import desks, incident_candidates
from server.model import assess, settings


def matrix_rates(cells):
    tp,fp,fn=(cells[k] for k in ("TP","FP","FN"))
    def ratio(a,b):return round(a/b,4) if b else None
    return {"precision":ratio(tp,tp+fp),"recall":ratio(tp,tp+fn),"f1":ratio(2*tp,2*tp+fp+fn),
            "false_positive_rate":ratio(fp,fp+cells["TN"]),"false_negative_rate":ratio(fn,fn+tp)}

async def measure(rows, live):
    matrices={};languages={}
    def tally(name,actual,predicted):
        cells=matrices.setdefault(name,dict(TP=0,TN=0,FP=0,FN=0))
        cells[("TP" if predicted else "FN") if actual else ("FP" if predicted else "TN")]+=1
    from server.intelligence import Category,directory
    from typing import get_args
    prior, by_id, elapsed, costs, missed, false_alarms = [], {}, [], [], [], []
    category_hits = emergencies = routed = desk_hits = actual_pairs = proposed = matched = provider_failures = 0
    for row in rows:
        # Predictions consume only the observation and previous observations/predictions.
        start = perf_counter()
        run = await assess(row["text"], row["location_id"], use_model=live)
        d = run.decision
        received = datetime.fromisoformat(row["reported_at"].replace("Z","+00:00")).timestamp()
        links = incident_candidates(row["text"], d.category, d.location, received, prior)
        elapsed.append(1000*(perf_counter()-start))
        costs.append(run.cost_usd)
        provider_failures += int(live and bool(run.fallback))
        previous_ids = [link["evidence_ref"].removeprefix("report:") for link in links]
        prior.append(dict(id=row["id"],text=row["text"],received=received,incident_id="candidate-"+row["id"],
                          category=d.category,location_id=d.location))
        gold = row["expected"]
        observed=languages.setdefault(row["language"],dict(cases=0,correct=0,assessed=0,routed=0,correct_routes=0,emergency={"TP":0,"TN":0,"FP":0,"FN":0}))
        observed["cases"]+=1;observed["correct"]+=d.category==gold["category"]
        observed["assessed"]+=d.category!="other";observed["routed"]+=bool(d.suggested_department)
        observed["correct_routes"]+=bool(d.suggested_department in gold["department_ids"])
        actual=bool(gold["emergency_indicators"]);pred=d.urgency=="P1"
        observed["emergency"][("TP" if pred else "FN") if actual else ("FP" if pred else "TN")]+=1
        for label in ("P1","P2","P3","P4"):tally("severity/"+label,gold["urgency"]==label,d.urgency==label)
        for label in get_args(Category):tally("category/"+label,gold["category"]==label,d.category==label)
        for desk in directory()["departments"]:
            label=desk["id"]
            tally("routing/"+label,label in gold["department_ids"],label==d.suggested_department)
        tally("emergency",bool(gold["emergency_indicators"]),d.urgency=="P1")
        for pid,g in by_id.items():tally("duplicate",bool(g and g==gold["incident_id"]),pid in previous_ids)
        category_hits += int(d.category == gold["category"])
        if d.suggested_department:
            routed += 1
            desk_hits += int(d.suggested_department in gold["department_ids"])
        if gold["emergency_indicators"]:
            emergencies += 1
            if d.urgency != "P1":
                missed.append(row["id"])
        elif d.urgency == "P1":
            false_alarms.append(row["id"])
        group = gold["incident_id"]
        actual_pairs += sum(bool(group and g==group) for g in by_id.values())
        matched += sum(bool(group and by_id[i]==group) for i in previous_ids)
        proposed += len(previous_ids)
        by_id[row["id"]] = group
    elapsed.sort()
    n = len(rows)
    for totals in languages.values():
        totals.update(classification_accuracy=round(totals["correct"]/totals["cases"],4),coverage=round(totals["routed"]/totals["cases"],4),
                      abstentions=totals["cases"]-totals["routed"],emergency_metrics=matrix_rates(totals["emergency"]))
    return dict(matrices=matrices,metrics={k:matrix_rates(v) for k,v in matrices.items()},by_language=languages,cases=n, classification_correct=category_hits,classification_accuracy=round(category_hits/n,4),
                emergency_cases=emergencies,emergency_recall=round(1-len(missed)/emergencies,4),
                emergency_false_negatives=missed,emergency_false_positives=false_alarms,route_candidates=routed,
                correct_candidates=desk_hits,department_precision=round(desk_hits/routed,4) if routed else None,
                route_abstentions=n-routed, route_coverage=round(routed/n,4),duplicate_pairs=actual_pairs,
                proposed_pairs=proposed,correct_pairs=matched,incident_link_precision=round(matched/proposed,4) if proposed else None,
                incident_link_recall=round(matched/actual_pairs,4) if actual_pairs else None,
                latency_ms_p50=round(elapsed[math.ceil(n*.5)-1],2),latency_ms_p95=round(elapsed[math.ceil(n*.95)-1],2),
                estimated_api_cost_usd_per_case=None if None in costs else sum(costs)/n,provider_failures=provider_failures)


async def benchmark(live):
    seen = {json.loads(l)["text"].casefold().strip() for l in (DATA/"grievances.jsonl").read_text(encoding="utf8").splitlines()}
    result = {"engine_files_sha256":{name:hashlib.sha256((ROOT/"server"/name).read_bytes()).hexdigest()
                                     for name in ("intelligence.py","model.py")}}
    availability=None
    if live and settings()[1]:
        probe=await assess("A water pipe leaks beside the fictional training hall.","municipal_corporation-249234")
        if probe.fallback:
            availability={"status":"not_run","reason":probe.fallback,"model":probe.model,"probe_attempts":probe.attempts}
    for name, file in (("regression",DATA/"evaluation.jsonl"),("blind",ROOT/"tests/assessment/blind.jsonl")):
        rows = [json.loads(l) for l in file.read_text(encoding="utf8").splitlines()]
        if len({r["id"] for r in rows}) != len(rows) or {r["language"] for r in rows} != {"hi","en","hinglish","awa","bho"}:
            raise ValueError(f"{name}: repeated identifiers or missing language coverage")
        for row in rows:
            text, gold = row["text"].casefold().strip(), row["expected"]
            if text in seen or not set(gold["department_ids"]) <= set(desks(gold["category"],row["location_id"])):
                raise ValueError(f"{row['id']}: split overlap or invalid desk annotation")
            seen.add(text)
        args = ["node","scripts/evaluate.mjs"] + (["--blind"] if name == "blind" else [])
        baseline = json.loads(subprocess.check_output(args,cwd=ROOT,encoding="utf8"))
        baseline["emergency_recall"] = round(1-len(baseline["emergency_false_negatives"])/baseline["emergency_cases"],4)
        result[name] = {"input_sha256":hashlib.sha256(file.read_bytes()).hexdigest(),"browser":baseline,
                        "deterministic":await measure(rows,False)}
        if availability:
            result[name]["hybrid"]=availability
        elif live and settings()[1]:
            result[name]["hybrid"] = await measure(rows, True)
        else:
            result[name]["hybrid"] = {"status":"not_run","reason":"missing_credentials" if not settings()[1] else "live_not_requested"}
    from server.tickets import separate_faults
    from server.oversight import integrity_signals
    from server.intelligence import safety
    fixture=json.loads((ROOT/"tests/assessment/workflow_checks.json").read_text(encoding="utf8"))
    result["workflow_checks"]={}
    for kind,items in fixture.items():
        matrix=dict(TP=0,TN=0,FP=0,FN=0)
        errors=[]
        for item in items:
            observation=item["text"]
            pred=bool(integrity_signals(observation)) if kind=="integrity" else bool(separate_faults(observation,"municipal_corporation-249234","",safety(observation)[0]))
            actual=item["positive"]
            matrix[("TP" if pred else "FN") if actual else ("FP" if pred else "TN")]+=1
            if pred!=actual:errors.append(item["id"])
        result["workflow_checks"][kind]={"sample":len(items),"matrix":matrix,"metrics":matrix_rates(matrix),"errors":errors}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true",help="Use the configured provider on both synthetic sets")
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    load_dotenv(ROOT/".env",override=False)
    rendered = json.dumps(asyncio.run(benchmark(args.live)),indent=2)
    if args.output:
        args.output.write_text(rendered+"\n",encoding="utf8")
    print(rendered)
