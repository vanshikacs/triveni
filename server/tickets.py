"""Create independently actionable civic tickets from separately reported faults."""
import json
import re
from uuid import uuid4
from .intelligence import deterministic, norm, TERMS

SEPARATOR = re.compile(r"[;।.!?\n,]+|\s+(?:and|also|aur|और|तथा|आउर|अउर)\s+", re.I)
FAULT = re.compile(r"broken|damage|pothole|leak|burst|out\b|fail|not working|blocked|overflow|unlit|garbage|crack|dark|बंद|टूट|टुट|खराब|बह |रिस|गड्ढ|अंधेर|लीक|नहीं जल|नाहीं जर|toot|tut|kharab|gaddh|leak|band",re.I)
CAUSAL = re.compile(r"because|causing|caused|due to|resulting|की वजह|के कारण|जिससे|isliye",re.I)
CIVIC = {'road','water','streetlight','power','sanitation','education','anganwadi','municipal'}

def separate_faults(report,place,label,has_safety):
    if has_safety or CAUSAL.search(report):return {}
    clauses=[s.strip() for s in SEPARATOR.split(report) if s.strip()]
    if not 2<=len(clauses)<=6:return {}
    # A shared predicate ("both ...", "dono kharab") can describe two distinct assets.
    shared=re.search(r"\b(?:dono|both)\b|दोनों",clauses[-1],re.I)
    if shared and len(clauses)==2:
        suffix=clauses[-1][shared.start():].strip()
        if FAULT.search(suffix) and not re.search(r"not damaged|not broken|kharab nahi|खराब नहीं",suffix,re.I):
            subjects=[clauses[0],clauses[1][:shared.start()].strip()]
            result={}
            for subject in subjects:
                evidence=subject+" "+suffix
                decision=deterministic(evidence,place,label)
                category=decision.category
                if category not in CIVIC or category in result or not any(norm(t) in norm(subject) for t in TERMS.get(category,[])):
                    break
                result[category]=[subject,suffix]
            if len(result)==2:return result
    parts={}
    for text in clauses:
        decision=deterministic(text,place,label)
        cat=decision.category
        if (cat not in CIVIC or decision.emergency_indicators or not FAULT.search(text)
                or not any(norm(term) in norm(text) for term in TERMS.get(cat,[]))):
            return {}
        parts.setdefault(cat,[]).append(text)
    return parts if len(parts)>=2 else {}

def split_independent(db,row):
    if db.execute("SELECT 1 FROM child_tickets WHERE parent=? OR child=?", (row["id"],row["id"])).fetchone():return
    parts=separate_faults(row["text"],row["location_id"],row["location_label"],row["safety"]!="[]")
    if not parts:return
    create_children(db,row,parts)

def create_children(db,row,parts,actor="rules",routes=None,reason=None):
    from .cases import audit,dump
    for ordinal,(category,clauses) in enumerate(parts.items(),1):
        text=" · ".join(clauses)
        d=deterministic(text,row["location_id"],row["location_label"])
        rid=uuid4()
        cid,iid="TC-"+rid.hex,"TI-"+rid.hex
        result=d.model_dump_json()
        effective=dump({**d.model_dump(),"category":category,"suggested_department":routes[category]}) if routes else result
        db.execute("INSERT INTO triage_incidents VALUES(?)",(iid,))
        db.execute("""INSERT INTO triage_cases(id,receipt,owner_hash,text,location_id,location_label,received,
                       stage,safety,incident_id,original,current,run_info,revision)
                       VALUES(?,?,?,?,?,?,?,'manual_review','[]',?,?,?,?,1)""",
                   (cid,str(rid),row["owner_hash"],text,row["location_id"],row["location_label"],row["received"],iid,
                    result,effective,dump(dict(fallback="split_rules_review",model_version="civic-split-v2",estimated_cost_usd=0,latency_ms=0))))
        db.execute("INSERT INTO child_tickets VALUES(?,?,?)",(cid,row["id"],ordinal))
        if routes:db.execute("UPDATE triage_cases SET reviewed=1,stage='reviewed' WHERE id=?",(cid,))
        audit(db,cid,"child_ticket_created",actor,rule_version="civic-split-v2",decision=routes[category] if routes else d.suggested_department,
              evidence_refs=["report:"+row["id"]],reason="Separate civic fault in an original report.")
    audit(db,row["id"],"report_split",actor,rule_version="civic-split-v2",decision={"children":len(parts)},reason_ref=reason)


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
