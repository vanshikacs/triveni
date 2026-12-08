"""Create independently actionable civic tickets from separately reported faults."""
import json
import re
from uuid import uuid4
from .intelligence import deterministic, norm, TERMS

SEPARATOR = re.compile(r"[;।.!?\n,]+|\s+(?:and|also|aur|और|तथा|आउर|अउर)\s+", re.I)
FAULT = re.compile(r"broken|damage|pothole|leak|burst|out\b|fail|not working|blocked|overflow|unlit|garbage|crack|dark|बंद|टूट|टुट|खराब|बह |रिस|गड्ढ|अंधेर|लीक|नहीं जल|नाहीं जर|toot|tut|kharab|gaddh|leak|band",re.I)
CAUSAL = re.compile(r"because|causing|caused|due to|resulting|की वजह|के कारण|जिससे|isliye",re.I)
CIVIC = {'road','water','streetlight','power','sanitation','school','anganwadi','municipal'}

def split_independent(db,row):
    from .cases import audit, dump
    if row["safety"]!="[]" or CAUSAL.search(row["text"]) or db.execute(
            "SELECT 1 FROM child_tickets WHERE parent=? OR child=?", (row["id"],row["id"])).fetchone():
        return
    clauses=[s.strip() for s in SEPARATOR.split(row["text"]) if s.strip()]
    if not 2<=len(clauses)<=6:return
    parts={}
    for text in clauses:
        decision=deterministic(text,row["location_id"],row["location_label"])
        cat=decision.category
        if (cat not in CIVIC or decision.emergency_indicators or not FAULT.search(text)
                or not any(norm(term) in norm(text) for term in TERMS.get(cat,[]))):
            return
        parts.setdefault(cat,[]).append(text)
    if len(parts)<2:return
    for ordinal,clauses in enumerate(parts.values(),1):
        text=" · ".join(clauses)
        d=deterministic(text,row["location_id"],row["location_label"])
        rid=uuid4()
        cid,iid="TC-"+rid.hex,"TI-"+rid.hex
        result=d.model_dump_json()
        db.execute("INSERT INTO triage_incidents VALUES(?)",(iid,))
        db.execute("""INSERT INTO triage_cases(id,receipt,owner_hash,text,location_id,location_label,received,
                       stage,safety,incident_id,original,current,run_info,revision)
                       VALUES(?,?,?,?,?,?,?,'manual_review','[]',?,?,?,?,1)""",
                   (cid,str(rid),row["owner_hash"],text,row["location_id"],row["location_label"],row["received"],iid,
                    result,result,dump(dict(fallback="split_rules_review",model_version="civic-split-v1",estimated_cost_usd=0,latency_ms=0))))
        db.execute("INSERT INTO child_tickets VALUES(?,?,?)",(cid,row["id"],ordinal))
        audit(db,cid,"child_ticket_created","rules",rule_version="civic-split-v1",decision=d.suggested_department,
              evidence_refs=["report:"+row["id"]],reason="Separate civic fault in an original report.")
    audit(db,row["id"],"report_split","rules",rule_version="civic-split-v1",decision={"children":len(parts)})


def children(db,parent,actor):
    from .cases import allowed
    from .operations import work
    items=[]
    for r in db.execute("""SELECT c.* FROM child_tickets t JOIN triage_cases c ON c.id=t.child
                WHERE t.parent=? ORDER BY t.ordinal""",(parent,)):
        if actor!="citizen" and not allowed(actor,r):continue
        d=json.loads(r["current"] or "{}")
        w=work(db,r["incident_id"])
        if db.execute("SELECT 1 FROM withdrawn_tickets WHERE child=?",(r["id"],)).fetchone():w["status"]="withdrawn"
        items.append({"id":r["id"],"category":d.get("category"),"department":d.get("suggested_department"),
                      "status":w["status"],"priority":d.get("urgency"),"summary":d.get("summary")})
    return items
