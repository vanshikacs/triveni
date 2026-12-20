"""Read-only checks for the team's Railway production service. Emit only release and aggregate evidence."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urljoin,urlsplit
import httpx
from dotenv import dotenv_values

ORIGIN="https://triveni-production.up.railway.app"
ROUTES=("/api/cases/with-media","/api/citizen/login","/api/staff/login","/api/citizen/local",
        "/api/citizen/local/push","/api/live/{audience}","/api/officer/notice-feed","/api/state/database/receipt")


def inspect(expected=None,protected=False):
    report={"origin":ORIGIN,"observed_utc":datetime.now(timezone.utc).isoformat()}
    with httpx.Client(base_url=ORIGIN,follow_redirects=False,timeout=15) as c:
        home=c.get("/").raise_for_status()
        release=c.get("/api/release").raise_for_status().json()
        if expected and release["commit"]!=expected:raise ValueError("Deployed commit differs from requested commit.")
        if release["frontend_sha256"]!=hashlib.sha256(home.content).hexdigest():raise ValueError("Frontend entry and API release differ.")
        assets=re.findall(r'<script\b[^>]*\bsrc="([^"]+)"',home.text)
        if not assets:raise ValueError("Missing frontend entry.")
        for asset in assets:
            absolute=urljoin(ORIGIN+"/",asset)
            if urlsplit(absolute).netloc!=urlsplit(ORIGIN).netloc:raise ValueError("Unexpected script origin.")
            body=c.get(absolute).raise_for_status().text
            if re.search(r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?/api",body):raise ValueError("Loopback API in deployed entry.")
        health=c.get("/api/health").raise_for_status().json()
        ready=c.get("/api/ready").raise_for_status().json()
        spec=c.get("/openapi.json").raise_for_status().json()
        if not health["ok"] or not ready["ready"] or any(r not in spec["paths"] for r in ROUTES):raise ValueError("Required service route or dependency unavailable.")
        report.update(release=release,frontend_entry=assets,api_version=spec["info"]["version"],checked_routes=ROUTES,
                      ready=True,configured_text_model=health.get("model"),presentation_gate_status=c.get("/presentation/").status_code,
                      presentation_api=("/presentation/api/{path}" in spec["paths"]))
        if protected:
            d=dotenv_values(".env")
            if not any((d.get(k) or "").rstrip("/")==ORIGIN for k in ("PUBLIC_BASE_URL","TRIVENI_PUBLIC_ORIGIN")) or not d.get("TRIVENI_REVIEWER_TOKEN"):
                raise ValueError("A matching production-origin reviewer configuration is required.")
            headers={"Authorization":"Bearer "+d["TRIVENI_REVIEWER_TOKEN"]}
            o=c.get("/api/state/database",headers=headers).raise_for_status().json()
            report["database"]={k:o[k] for k in ("schema_version","database","attachment_storage","configuration")}
            first=c.get("/api/live/staff",params={"wait":0},headers=headers).raise_for_status().json()["cursor"]
            follow=c.get("/api/live/staff",params={"cursor":first,"wait":1},headers=headers).raise_for_status().json()
            report["staff_live_cursor"]=bool(first and follow["cursor"])
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit")
    parser.add_argument("--protected",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    data=json.dumps(inspect(args.commit,args.protected),indent=2)+"\n"
    if args.output:args.output.write_text(data,encoding="utf8")
    print(data)
