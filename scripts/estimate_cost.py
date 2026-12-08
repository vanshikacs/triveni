"""Scenario calculator. All dollar inputs are illustrative assumptions and editable in JSON."""
import argparse
import json
import math
from pathlib import Path

DEFAULTS=dict(complaints=1000,emergency_sessions=40,input_tokens=800,output_tokens=150,review_fraction=.05,
              input_usd_per_m=.30,output_usd_per_m=1.20,review_input_usd_per_m=1,review_output_usd_per_m=4,
              speech_minutes=3,stt_usd_per_min=.006,tts_usd_per_min=.008,rtc_participants=2,rtc_usd_per_person_min=.001,
              translation_input_tokens=600,translation_output_tokens=200,maps_usd_per_report=0,hosting_usd_month=12,
              database_usd_month=4,storage_usd_month=2,bandwidth_usd_month=2,monitoring_usd_month=2)

def estimate(v):
    if any(type(x) not in (float,int) or not math.isfinite(x) or x<0 for x in v.values()) or v["complaints"]<=0 or v["review_fraction"]>1:
        raise ValueError("Supply finite nonnegative assumptions, positive complaint volume, and a review fraction between 0 and 1.")
    tokens=lambda i,o,ri,ro:(v[i]*v[ri]+v[o]*v[ro])/1e6
    text=tokens("input_tokens","output_tokens","input_usd_per_m","output_usd_per_m")+v["review_fraction"]*tokens("input_tokens","output_tokens","review_input_usd_per_m","review_output_usd_per_m")
    fixed=sum(v[k] for k in ("hosting_usd_month","database_usd_month","storage_usd_month","bandwidth_usd_month","monitoring_usd_month"))
    emergency=v["speech_minutes"]*(v["stt_usd_per_min"]+v["tts_usd_per_min"]+v["rtc_participants"]*v["rtc_usd_per_person_min"])+tokens("translation_input_tokens","translation_output_tokens","input_usd_per_m","output_usd_per_m")
    total=fixed+v["complaints"]*(text+v["maps_usd_per_report"])+emergency*v["emergency_sessions"]
    return {k:round(n,6) for k,n in dict(fixed_month_usd=fixed,ordinary_inference_usd=text,incremental_emergency_session_usd=emergency,
              ordinary_with_fixed_allocation_usd=fixed/v["complaints"]+text+v["maps_usd_per_report"],monthly_total_usd=total,blended_per_complaint_usd=total/v["complaints"]).items()}

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--assumptions",type=Path,help="JSON overrides for any printed assumptions")
    args=cli.parse_args()
    overrides=json.loads(args.assumptions.read_text()) if args.assumptions else {}
    if not overrides.keys()<=DEFAULTS.keys():cli.error("Unrecognized assumption name")
    for name,vol in (("illustrative pilot",{}),("illustrative statewide",dict(complaints=100000,emergency_sessions=4000,hosting_usd_month=450,database_usd_month=240,storage_usd_month=75,bandwidth_usd_month=90,monitoring_usd_month=60))):
        values={**DEFAULTS,**vol,**overrides}
        print(json.dumps(dict(scenario=name,assumptions=values,estimate=estimate(values))))
