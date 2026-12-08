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
from unittest.mock import patch
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4
import httpx
from server.datasets import ROOT
from server.serve import railway_database

class ReleaseService(unittest.TestCase):
    def test_volume_configuration_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"mount"
            root.mkdir()
            target=root/"intended.sqlite3"
            with patch.dict(os.environ,{"RAILWAY_VOLUME_MOUNT_PATH":"","TRIVENI_DATA_DB":str(target),"TRIVENI_INITIALIZE_EMPTY_VOLUME":"0"}):
                with self.assertRaisesRegex(SystemExit,"volume unavailable"):railway_database()
                os.environ["RAILWAY_VOLUME_MOUNT_PATH"]=str(root)
                os.environ["TRIVENI_DATA_DB"]=""
                with self.assertRaisesRegex(SystemExit,"is unset"):railway_database()
                os.environ["TRIVENI_DATA_DB"]=str(root.parent/"outside.sqlite3")
                with self.assertRaisesRegex(SystemExit,"inside the Railway volume"):railway_database()
                os.environ["TRIVENI_DATA_DB"]=str(root)
                with self.assertRaisesRegex(SystemExit,"Include the SQLite filename"):railway_database()
                os.environ["TRIVENI_DATA_DB"]=str(target)
                os.environ["TRIVENI_INITIALIZE_EMPTY_VOLUME"]="1"
                backup=root/"previous.sqlite3"
                backup.write_bytes(b"existing backup")
                with self.assertRaisesRegex(SystemExit,"requires an empty volume"):railway_database()
                self.assertFalse(target.exists())
                self.assertEqual(backup.read_bytes(),b"existing backup")
                recovered=root/"lost+found"
                recovered.mkdir()
                backup.rename(recovered/"recovered.sqlite3")
                with self.assertRaisesRegex(SystemExit,"requires an empty volume"):railway_database()

    def test_existing_volume_only_and_restart(self):
        self.check_restart(first_deployment=False)

    def test_first_deployment_and_restart(self):
        self.check_restart(first_deployment=True)

    def check_restart(self,first_deployment):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"existing.sqlite3"
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                port=sock.getsockname()[1]
            env={**os.environ,"RAILWAY_ENVIRONMENT_ID":"integration-fixture","RAILWAY_VOLUME_MOUNT_PATH":tmp,
                 "TRIVENI_DATA_DB":str(path),"TRIVENI_INITIALIZE_EMPTY_VOLUME":"0","PORT":str(port),"OPENAI_API_KEY":"","ANTHROPIC_API_KEY":"",
                 "TRIVENI_LLM_API_KEY":"","TRIVENI_DESK_ACCOUNTS":"{}","TRIVENI_EMBEDDING_MODEL":""}
            cmd=[sys.executable,"-m","server.serve"]
            missing=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,timeout=15)
            self.assertNotEqual(missing.returncode,0)
            self.assertFalse(path.exists())
            if first_deployment:
                (Path(tmp)/"lost+found").mkdir()
                env["TRIVENI_INITIALIZE_EMPTY_VOLUME"]="1"
            else:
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
            env.pop("TRIVENI_INITIALIZE_EMPTY_VOLUME")
            with serving() as client:
                self.assertEqual(client.get("/api/cases/"+cid,headers=owner).json()["id"],cid)
            if not first_deployment:
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute("SELECT n FROM deployment_sentinel").fetchall(),[(17,)])
