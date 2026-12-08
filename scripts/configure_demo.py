"""Create private local demo credentials without printing or replacing existing secrets."""
import json
from pathlib import Path
import secrets

from dotenv import dotenv_values, set_key

root=Path(__file__).resolve().parents[1]
path=root/".env"
if not path.exists():
    path.write_bytes((root/".env.example").read_bytes())
config=dotenv_values(path)
for key in ("TRIVENI_OFFICER_TOKEN","TRIVENI_REVIEWER_TOKEN","TRIVENI_DEMO_SECRET"):
    if not config.get(key):
        set_key(str(path),key,secrets.token_urlsafe(36))
if not json.loads(config.get("TRIVENI_DESK_ACCOUNTS") or "{}"):
    account={"water-team":{"department":"TRV-water-urban","token":secrets.token_urlsafe(36)}}
    set_key(str(path),"TRIVENI_DESK_ACCOUNTS",json.dumps(account,separators=(",",":")))
set_key(str(path),"TRIVENI_DEMO_MODE","1")
set_key(str(path),"TRIVENI_SERVE_WEB","1")
print("Local demo configured. Staff credentials are in the private .env file.")
