"""Boot the exact release entry point against an existing temporary volume, then restart it."""
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4
import httpx
from server.datasets import ROOT

class ReleaseService(unittest.TestCase):
    def test_existing_volume_only_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"existing.sqlite3"
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                port=sock.getsockname()[1]
            env={**os.environ,"RAILWAY_ENVIRONMENT_ID":"integration-fixture","RAILWAY_VOLUME_MOUNT_PATH":tmp,
                 "TRIVENI_DATA_DB":str(path),"PORT":str(port),"OPENAI_API_KEY":"","ANTHROPIC_API_KEY":"",
                 "TRIVENI_LLM_API_KEY":"","TRIVENI_DESK_ACCOUNTS":"{}","TRIVENI_EMBEDDING_MODEL":""}
            cmd=[sys.executable,"-m","server.serve"]
            missing=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,timeout=15)
            self.assertNotEqual(missing.returncode,0)
            self.assertFalse(path.exists())
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("CREATE TABLE deployment_sentinel(n INTEGER)")
                db.execute("INSERT INTO deployment_sentinel VALUES(17)")
            @contextmanager
            def serving():
                proc=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                try:
                    with httpx.Client(base_url=f"http://127.0.0.1:{port}",trust_env=False,timeout=3) as client:
                        for _ in range(120):
                            self.assertIsNone(proc.poll(),"Release process exited during startup")
                            try:
                                if client.get("/api/health").json().get("ok"):break
                            except httpx.HTTPError:pass
                            time.sleep(.1)
                        else:self.fail("Service did not start")
                        yield client
                finally:
                    proc.terminate()
                    proc.wait(timeout=10)
            owner={"X-Case-Token":secrets.token_urlsafe(32)}
            with serving() as client:
                self.assertIn("text/html",client.get("/").headers["content-type"])
                self.assertEqual(client.get("/api/recognition").json(),{})
                self.assertEqual(client.get("/api/officer/incidents").status_code,403)
                case=client.post("/api/cases",headers=owner,json={"request_id":str(uuid4()),"text":"Synthetic road repair request."})
                case.raise_for_status()
                cid=case.json()["id"]
            with serving() as client:
                self.assertEqual(client.get("/api/cases/"+cid,headers=owner).json()["id"],cid)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT n FROM deployment_sentinel").fetchall(),[(17,)])
