"""Twilio WhatsApp configuration and its private, value-free operator diagnostic."""

import argparse
import ipaddress
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit


SENDERS = ("TWILIO_WHATSAPP_FROM", "TWILIO_WHATSAPP_NUMBER")
ORIGINS = ("PUBLIC_BASE_URL", "TRIVENI_PUBLIC_ORIGIN")
DOMAIN = "RAILWAY_PUBLIC_DOMAIN"
MODES = {"sandbox", "production"}
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"


def selected(env, names):
    return next((name for name in names if env.get(name, "").strip()), None)


def normalize_sender(value):
    match = re.fullmatch(r"(?:whatsapp:)?(\+[1-9][0-9]{6,14})", value.strip(), re.I)
    return "whatsapp:" + match[1] if match else ""


def configured_sender(env=os.environ):
    return normalize_sender(env.get(selected(env, SENDERS) or "", ""))


def hostname(value):
    return len(value) <= 253 and all(re.fullmatch(LABEL, label) for label in value.split("."))


def https_origin(value):
    value = value.strip()
    if re.search(r"[\s\x00-\x1f\x7f?#\\@]", value):
        return ""
    try:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.path not in ("", "/"):
            return ""
        if url.port == 0 or url.netloc.endswith(":"):
            return ""
        if ":" in url.hostname:
            ipaddress.IPv6Address(url.hostname)
            if not re.fullmatch(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", url.netloc):
                return ""
        elif not hostname(url.hostname):
            return ""
    except ValueError:
        return ""
    return "https://" + url.netloc


def origin_source(env):
    names = ORIGINS + (DOMAIN,) if env.get("RAILWAY_ENVIRONMENT_ID", "").strip() else ORIGINS
    return selected(env, names)


def origin(env=os.environ):
    source = origin_source(env)
    value = env.get(source or "", "").strip()
    if source == DOMAIN:
        return "https://" + value if hostname(value) else ""
    return https_origin(value)


# Validators describe locally verifiable requirements. Provider credentials are opaque.
CHECKS = {
    "TWILIO_ACCOUNT_SID": lambda v: re.fullmatch(r"AC[0-9a-fA-F]{32}", v),
    "TWILIO_AUTH_TOKEN": lambda v: v.isascii() and v.isprintable() and not any(c.isspace() for c in v),
    "TRIVENI_CHANNEL_SECRET": lambda v: len(v) >= 32,
    "TRIVENI_WHATSAPP_MODE": lambda v: v.strip().lower() in MODES,
    **dict.fromkeys(SENDERS, normalize_sender),
    **dict.fromkeys(ORIGINS, https_origin),
    DOMAIN: lambda v: hostname(v.strip()),
}
REQUIRED = ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TRIVENI_CHANNEL_SECRET", "TRIVENI_WHATSAPP_MODE")
OPTIONAL = {
    "TRIVENI_WHATSAPP_SANDBOX_JOIN": bool,
    **dict.fromkeys(("TWILIO_WHATSAPP_UPDATE_TEMPLATE_SID", "TWILIO_WHATSAPP_REMINDER_TEMPLATE_SID"),
                    re.compile(r"HX[0-9a-fA-F]{32}").fullmatch),
}


def setting(env, name, validate):
    if name not in env:
        return "missing"
    value = env[name]
    if not value.strip():
        return "empty"
    return "present" if validate(value) else "invalid"


def diagnosis(env):
    states = {key: setting(env, key, validate) for key, validate in CHECKS.items()}
    blockers = [key for key in REQUIRED if states[key] != "present"]
    sender_key = selected(env, SENDERS)
    origin_key = origin_source(env)
    if not sender_key or states[sender_key] != "present":
        blockers.append(sender_key or "TWILIO_WHATSAPP_FROM or TWILIO_WHATSAPP_NUMBER")
    if not origin_key or states[origin_key] != "present":
        blockers.append(origin_key or "public HTTPS origin")
    return {
        "mode": "unconfigured" if blockers else env["TRIVENI_WHATSAPP_MODE"].strip().lower(),
        "blockers": blockers,
        "settings": states,
        "sender_source": sender_key,
        "origin_source": origin_key,
    }


def mode():
    return diagnosis(os.environ)["mode"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, help="Load local defaults from this file.")
    args = parser.parse_args()
    if args.env_file is not None:
        if not args.env_file.is_file():
            parser.error("Environment file not found.")
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=False)
    report = diagnosis(os.environ)
    report["optional"] = {key: setting(os.environ, key, validate) for key, validate in OPTIONAL.items()}
    sha = os.getenv("RAILWAY_GIT_COMMIT_SHA", "")
    report["deployed_commit"] = sha if re.fullmatch(r"[0-9a-f]{40}", sha) else None
    print(json.dumps(report, indent=2))
    return int(bool(report["blockers"]))


if __name__ == "__main__":
    raise SystemExit(main())
