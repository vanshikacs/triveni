"""Check tracked files and the built public bundle without printing credential values."""
import json
from pathlib import Path
import subprocess

from dotenv import dotenv_values

from server.datasets import ROOT


def check():
    tracked=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().split("\0")
    if any(Path(p).name=="presenter-accounts.json" or (Path(p).name.startswith(".env") and Path(p).name!=".env.example") or
           Path(p).suffix in {".db",".sqlite3",".sqlite"} for p in tracked):
        raise ValueError("Private environment or database tracked in Git")
    env=dotenv_values(ROOT/".env")
    private=[v for k,v in env.items() if v and k.endswith(("_TOKEN","_API_KEY","_SECRET","_CERTIFICATE","_PRIVATE_KEY"))]
    private.extend(a["token"] for a in json.loads(env.get("TRIVENI_DESK_ACCOUNTS") or "{}").values())
    public=[p for p in (ROOT/"dist").rglob("*") if p.is_file()]
    assert public and (ROOT/"dist/index.html").is_file(),"Build first"
    for p in public:
        data=p.read_bytes()
        if any(v.encode() in data for v in private):
            raise ValueError("A configured secret appeared in the public build")
    print(f"PASS: Git private-file exclusion and {len(public)} built files checked.")


if __name__=="__main__":
    check()
