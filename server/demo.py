"""Install the existing 12+1 synthetic pipeline exercise through the live case workflow."""
import argparse
import asyncio
import hmac
import json
import os
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv

from .cases import Correction, Intake, connection, correct, initialize, process, receive
from .datasets import DATA, ROOT


def receipt_for(code):
    rid=uuid5(NAMESPACE_URL,"urn:triveni:synthetic-demo:v1:"+code)
    token=hmac.digest(os.environ["TRIVENI_DEMO_SECRET"].encode(),rid.bytes,"sha256").hex()
    return {"request_id":str(rid),"token":token}


async def seed(*, blue_gate_location=""):
    if os.getenv("TRIVENI_DEMO_MODE")!="1" or len(os.getenv("TRIVENI_DEMO_SECRET",""))<32:
        raise ValueError("Use a demo instance with TRIVENI_DEMO_MODE=1 and TRIVENI_DEMO_SECRET of at least 32 characters.")
    officer=os.getenv("TRIVENI_OFFICER_TOKEN","")
    if len(officer)<24:
        raise ValueError("Configure TRIVENI_OFFICER_TOKEN before seeding.")
    initialize()
    reports=[json.loads(line) for line in (DATA/"grievances.jsonl").read_text(encoding="utf8").splitlines()][:13]
    home=None
    for idx,r in enumerate(reports):
        receipt=receipt_for(r["id"])
        cid="TC-"+receipt["request_id"].replace("-","")
        with connection() as db:
            finished=db.execute("SELECT 1 FROM triage_log WHERE case_id=? AND action='synthetic_demo_ready'",(cid,)).fetchone()
        if idx==0:
            home="TI-"+cid[3:]
        if finished:
            continue
        body=Intake(request_id=receipt["request_id"],text=r["text"],location_id=r["location_id"],
                    location=blue_gate_location if idx<12 else "")
        receive(body,receipt["token"])
        case=await process(cid,receipt["token"],"")
        target=home if idx<12 else "TI-"+cid[3:]
        reassessed = case["current"]["urgency"]=="P1" and r["id"]=="D-006" and "पानी नहीं चढ़ा" in r["text"]
        reason = ("Synthetic officer reassessment: water failed to reach the upper floor; the report describes loss of supply."
                  if reassessed else "Synthetic exercise: reviewed pipe identity and reported landmark.")
        correct(cid,Correction(revision=case["revision"],category="water",urgency="P2",department="TRV-water-urban",
                incident_id=target,reason=reason,danger_reassessed=reassessed),"Bearer "+officer)
        from .cases import audit
        with connection(True) as db:
            audit(db,cid,"synthetic_demo_ready","system",fixture_id=r["id"],decision=target)
    print("13 synthetic case receipts prepared. Blue-gate repair exercise: 12 cases. Library repair: 1 case.")


if __name__=="__main__":
    load_dotenv(ROOT/".env")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt",choices=[f"D-{i:03}" for i in range(1,14)])
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    asyncio.run(seed())
    if args.receipt:
        if not args.out:
            parser.error("Use --out for the private synthetic receipt file.")
        with args.out.open("x",encoding="utf8") as f:
            json.dump(receipt_for(args.receipt),f)
