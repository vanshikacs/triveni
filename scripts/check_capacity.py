"""Bounded loopback-only HTTP measurements and process restart against a disposable database."""
import argparse
import asyncio
from collections import Counter, defaultdict
from contextlib import contextmanager, closing
import json
import math
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import threading
from uuid import uuid4

import httpx


@contextmanager
def service(env):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port=probe.getsockname()[1]
    url=f"http://127.0.0.1:{port}"
    proc=subprocess.Popen([sys.executable, "-m","scripts.check_capacity","--serve-test-port",str(port)],
                          env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    try:
        with httpx.Client(trust_env=False) as client:
            for _ in range(150):
                if proc.poll() is not None:
                    raise RuntimeError("Test service exited")
                try:
                    if client.get(url+"/api/health",timeout=1).is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.05)
            else:
                raise RuntimeError("Test service did not become ready")
        yield url,int(proc.stdout.readline())
    finally:
        proc.communicate("stop\n",timeout=20)
        if proc.returncode:
            raise RuntimeError("Test service failed during shutdown")


def summary(values):
    data=sorted(values)
    return {k:round(data[math.ceil(len(data)*p)-1],2) for k,p in (("p50_ms",.5),("p95_ms",.95))} if data else {}


def peak_memory(pid):
    if sys.platform=="win32":
        size=subprocess.check_output(["powershell","-NoProfile","-Command",f"(Get-Process -Id {pid}).PeakWorkingSet64"])
        return round(int(size)/1048576,1)
    status=Path(f"/proc/{pid}/status")
    if status.exists():
        return round(int(next(l for l in status.read_text().splitlines() if l.startswith("VmHWM:")).split()[1])/1024,1)
    return None


async def run():
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"test.sqlite3"
        env={**os.environ,"TRIVENI_DATA_DB":str(db),"TRIVENI_SERVE_WEB":"1","TRIVENI_DESK_ACCOUNTS":"{}",
             "TRIVENI_OFFICER_TOKEN":secrets.token_urlsafe(32),"TRIVENI_REVIEWER_TOKEN":secrets.token_urlsafe(32),
             "TRIVENI_LLM_API_KEY":"","OPENAI_API_KEY":"","ANTHROPIC_API_KEY":""}
        staff={"Authorization":"Bearer "+env["TRIVENI_REVIEWER_TOKEN"]}
        account={"alias":"restart_test","password":secrets.token_urlsafe(28)}
        owner={"X-Case-Token":secrets.token_urlsafe(32)}
        body={"text":"Water pipe is leaking beside the library.","location_id":"municipal_corporation-249234"}
        report={"waves":[]}
        with service(env) as (url,pid):
            async with httpx.AsyncClient(base_url=url+"/api", timeout=25,trust_env=False,
                                         limits=httpx.Limits(max_connections=100)) as client:
                (await client.post("/citizen/register",json=account)).raise_for_status()
                session=(await client.post("/citizen/login",json=account)).raise_for_status().json()["token"]
                first=await client.post("/cases",headers={**owner,"Authorization":"Bearer "+session},json={**body,"request_id":str(uuid4())})
                first.raise_for_status()
                cid=first.json()["id"]
                for users in (10,25,50,100):
                    outcomes=Counter()
                    times=defaultdict(list)
                    async def visit(i):
                        role=("intake","timeline","inbox","state","timeline")[i%5]
                        start=time.perf_counter()
                        try:
                            if role=="intake":
                                res=await client.post("/cases",headers=owner,json={**body,"request_id":str(uuid4())})
                            elif role=="timeline":
                                res=await client.get("/cases/"+cid+"/timeline",headers=owner)
                            else:
                                res=await client.get("/state" if role=="state" else "/officer/incidents",headers=staff)
                            outcome=str(res.status_code)
                        except httpx.HTTPError as exc:
                            outcome=type(exc).__name__
                        if outcome=="200":
                            times[role].append(1000*(time.perf_counter()-start))
                        outcomes[outcome]+=1
                    start=time.perf_counter()
                    await asyncio.gather(*(visit(i) for i in range(users)))
                    report["waves"].append(dict(users=users,outcomes=dict(outcomes),elapsed_ms=round((time.perf_counter()-start)*1000),
                                                by_endpoint={k:summary(v) for k,v in times.items()}))
                for _ in range(100):
                    with closing(sqlite3.connect(db)) as con:
                        pending=con.execute("SELECT count(*) FROM triage_cases WHERE run_info IS NULL").fetchone()[0]
                    if not pending:
                        break
                    await asyncio.sleep(.1)
                assert not pending
                (await client.post("/officer/cases/"+cid+"/action",headers=staff,json={
                    "action":"assign","revision":0,"assignee":"Exercise officer","note":"Repair inspection assigned."})).raise_for_status()
                (await client.post("/cases/"+cid+"/communications",headers=owner,json={
                    "channel":"private","note":"The library pipe still needs inspection."})).raise_for_status()
                report["server_peak_rss_mib"]=peak_memory(pid)
        with closing(sqlite3.connect(db)) as con:
            latency=[r[0] for r in con.execute("SELECT json_extract(run_info,'$.latency_ms') FROM triage_cases")]
            report["engine"]=summary(latency)
            report["rows"]=len(latency)
            assert report["rows"]==1+sum(w["users"]//5 for w in report["waves"])
            times=[]
            for _ in range(100):
                start=time.perf_counter()
                con.execute("SELECT stage FROM triage_cases WHERE id=?",(cid,)).fetchone()
                times.append(1000*(time.perf_counter()-start))
            report["indexed_case_lookup"]=summary(times)
            report["query_plan"]=con.execute("EXPLAIN QUERY PLAN SELECT stage FROM triage_cases WHERE id=?",(cid,)).fetchone()[-1]
        def check_account(client):
            tickets=client.post("/citizen/login",json=account).raise_for_status().json()["receipts"]
            assert len(tickets)==1
            auth={"X-Case-Token":tickets[0]["token"]}
            detail=client.get("/cases/"+cid+"/timeline",headers=auth).raise_for_status().json()
            assert detail["work"]["assignee"]=="Exercise officer"
            assert any(e["kind"]=="officer_assigned" for e in detail["timeline"])
            thread=client.get("/cases/"+cid+"/communications",headers=auth).raise_for_status().json()
            assert any(e["note"]=="The library pipe still needs inspection." for e in thread["channels"]["private"])
        with service(env) as (url,_),httpx.Client(base_url=url+"/api",trust_env=False) as client:
            check_account(client)
            assert client.get("/cases/"+cid+"/timeline",headers=owner).json()["case"]["id"]==cid
            assert client.get("/officer/session",headers=staff).json()["role"]=="reviewer"
            assert client.get("/state",headers=staff).json()["complaints"]==report["rows"]
            report["restart_verified"]=True
        restored=Path(tmp)/"restored.sqlite3"
        with closing(sqlite3.connect(db)) as src,closing(sqlite3.connect(restored)) as dst:
            src.backup(dst)
            assert dst.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        with service({**env,"TRIVENI_DATA_DB":str(restored)}) as (url,_),httpx.Client(base_url=url+"/api",trust_env=False) as client:
            check_account(client)
            assert client.get("/cases/"+cid+"/timeline",headers=owner).json()["case"]["id"]==cid
            assert client.get("/state",headers=staff).json()["complaints"]==report["rows"]
            assert client.get("/officer/cases/"+cid+"/audit",headers=staff).json()[0]["action"]=="received"
            report["restore_verified"]=True
        return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    parser.add_argument("--serve-test-port",type=int,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.serve_test_port:
        import uvicorn
        server=uvicorn.Server(uvicorn.Config("server.main:app",host="127.0.0.1",port=args.serve_test_port,log_level="error"))
        print(os.getpid(),flush=True)
        def stop_on_input():
            sys.stdin.readline()
            server.should_exit=True
        threading.Thread(target=stop_on_input,daemon=True).start()
        server.run()
        sys.exit(0)
    report=asyncio.run(run())
    rendered=json.dumps(report,indent=2)
    print(rendered)
    if args.output:
        args.output.write_text(rendered+"\n",encoding="utf8")
    raise SystemExit(int(any(set(w["outcomes"])!={"200"} for w in report["waves"])))
