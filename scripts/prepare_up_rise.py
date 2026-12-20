"""Prepare private presenter files or register the two citizens on the pinned staging release."""
import argparse
import base64
from getpass import getpass
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from .community_demo import AREA


def save_new(path, value):
    if path.exists():
        return
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf8") as stream:
        json.dump(value, stream, indent=2)


def prepare(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker = root/"community-demo-v1"
    if not marker.exists() and not any(root.iterdir()):
        marker.write_text("TRIVENI synthetic local activity", encoding="ascii")
    if not marker.is_file() or marker.read_text(encoding="ascii") != "TRIVENI synthetic local activity":
        raise ValueError("Choose an empty private presenter directory.")
    accounts = root/"presenter-accounts.json"
    save_new(accounts, {k:secrets.token_urlsafe(32) for k in ("citizen_a","citizen_b","roads_officer","administrator")})
    creds = json.loads(accounts.read_text(encoding="utf8"))
    variables = root/"railway-private.json"
    if not variables.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        def encode(value):
            return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")
        save_new(variables, {
            "TRIVENI_WEB_PUSH_ENABLED":"1",
            "TRIVENI_VAPID_SUBJECT":"https://triveni-production.up.railway.app/",
            "TRIVENI_VAPID_PUBLIC_KEY":encode(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)),
            "TRIVENI_VAPID_PRIVATE_KEY":encode(key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())),
            "TRIVENI_DATA_DB":"/data/up-rise.sqlite3",
            "TRIVENI_REVIEWER_TOKEN":creds["administrator"],
            "TRIVENI_DESK_ACCOUNTS":json.dumps({"roads_officer":{"department":"TRV-roads","location_ids":[AREA],"token":creds["roads_officer"]}})
        })
    return creds


def register(root, origin, revision):
    host=urlsplit(origin)
    if host.scheme!="https" or not re.fullmatch(r"[a-z0-9-]+\.up\.railway\.app",host.netloc) or host.path not in ("","/") or host.query or host.fragment:
        raise ValueError("Supply the staging service's Railway HTTPS origin.")
    if host.hostname=="triveni-production.up.railway.app":
        raise ValueError("Select the dedicated staging service.")
    if not re.fullmatch(r"[0-9a-f]{40}",revision):
        raise ValueError("Supply the full release commit.")
    creds=prepare(root)
    with httpx.Client(base_url=origin.rstrip("/")+"/api/",timeout=15,follow_redirects=False) as client:
        response=client.get("release")
        response.raise_for_status()
        if response.json().get("commit")!=revision:
            raise ValueError("Staging release differs from the requested commit.")
        response=client.get("ready")
        response.raise_for_status()
        if response.json().get("ready") is not True:
            raise ValueError("Staging storage is unavailable.")
        for alias in ("citizen_a","citizen_b"):
            body={"alias":alias,"password":creds[alias]}
            created=client.post("citizen/register",json=body)
            if created.status_code!=409:
                created.raise_for_status()
            login=client.post("citizen/login",json=body)
            login.raise_for_status()
            headers={"Authorization":"Bearer "+login.json()["token"]}
            try:
                client.post("citizen/local/preferences",headers=headers,json={"enabled":True,"locality":AREA}).raise_for_status()
            finally:
                client.post("citizen/logout",headers=headers,json={}).raise_for_status()


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workspace",type=Path,required=True)
    cli.add_argument("--register-origin")
    cli.add_argument("--commit")
    cli.add_argument("--presentation",action="store_true",help="Prepare private variables for the protected /presentation/ tenant.")
    args=cli.parse_args()
    if args.presentation:
        accounts=prepare(args.workspace)
        codes=secrets.SystemRandom().sample(range(1000,10000),2)
        save_new(args.workspace/"citizen-demo-codes.json",dict(zip(("citizen_a","citizen_b"),map(str,codes))))
        target=args.workspace/"presentation-private.json"
        if not target.exists():
            pin=os.getenv("TRIVENI_SETUP_PIN") or getpass("Demonstration officer PIN: ")
            if not re.fullmatch(r"[0-9]{5}",pin):raise SystemExit("Enter the five-digit presentation PIN.")
            save_new(target,{"TRIVENI_PRESENTATION_ENABLED":"1","TRIVENI_PRESENTATION_ACCESS_TOKEN":secrets.token_urlsafe(40),
                             "TRIVENI_PRESENTATION_PIN":pin,"TRIVENI_PRESENTATION_ACCOUNTS":json.dumps(accounts)})
    elif args.register_origin:
        register(args.workspace,args.register_origin,args.commit or "")
    else:
        prepare(args.workspace)
    print("Private presenter files:",args.workspace.resolve())
