"""Check the five connected incidents through a running loopback jury application."""
import argparse
import re
import zlib
import httpx

def check(port):
    expected={"water":("TRV-water-urban","in_progress"),"power":("TRV-power","clarification_required"),"road":("TRV-roads","assigned"),
              "sanitation":("TRV-sanitation","verified"),"traffic":("TRV-police","escalated")}
    with httpx.Client(base_url=f"http://127.0.0.1:{port}/api/",trust_env=False,timeout=40) as client:
        def get(path,headers=None):
            response=client.get(path,headers=headers);response.raise_for_status();return response.json()
        assert get("health").get("fictional_workspace")
        scenes=client.post("showcase/enter/citizen",json={}).json()["featured"]
        admin={"Authorization":"Bearer "+client.post("showcase/enter/supervisor",json={}).json()["token"]}
        assert len(scenes)==5 and {s["slug"] for s in scenes}==set(expected)
        parents=set()
        for s in scenes:
            dept,status=expected[s["slug"]]
            cid="TC-"+s["request_id"].replace("-","")
            owner={"X-Case-Token":s["token"]}
            details=get("cases/"+cid+"/timeline",owner)
            staff=get("officer/command-center/"+cid,admin)
            iid=details["case"]["incident_id"];parents.add(iid)
            assert staff["case"]["incident_id"]==iid and staff["work"]["status"]==status
            point=get("cases/"+cid+"/map",owner)
            assert point["pin"] and point["department"]==dept and point["office"]["distance_m"]>=0
            comm=get("cases/"+cid+"/communications",owner)["channels"]
            assert comm["private"] and comm["official"]
            history=get("officer/notifications?case_id="+cid,admin)
            assert any(n["department"]==dept for n in history)
            path="officer/cases/"+cid+"/briefs"
            versions=get(path,admin);pdf=client.get(path+"/"+str(versions[0]["version"]),headers=admin)
            pdf.raise_for_status();assert pdf.content.startswith(b"%PDF-")
            if s["slug"] in {"water","power","sanitation"}:
                # The output's embedded Unicode mapping must actually include Devanagari.
                maps=[]
                for block in re.findall(rb"stream\r?\n(.*?)\r?\nendstream",pdf.content,re.S):
                    try:raw=zlib.decompress(block)
                    except zlib.error:raw=block
                    if b"begincmap" in raw:maps.append(raw)
                assert re.search(rb"<09[0-7][0-9A-Fa-f]",b"".join(maps))
            assert client.get(path+"/"+str(versions[0]["version"])).status_code==403
            print(s["slug"],dept,status,len(versions),"versions",pdf.headers["content-type"])
        assert len(parents)==5

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--port",type=int,default=5176)
    check(parser.parse_args().port)
