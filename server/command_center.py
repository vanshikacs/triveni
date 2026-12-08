"""Read models for the command center, using the same district and desk scope as the inbox."""
import json
import time

from fastapi import APIRouter, Header
from .cases import connection, row_for, staff, scoped
from .governance import inbox
from .observations import pin, reports
from .operations import ticket_detail

router = APIRouter(prefix="/api/officer/command-center")


@router.get("")
def overview(authorization: str = Header(default="")):
    actor = staff(authorization)
    now = time.time()
    with connection() as db:
        rows = inbox(db, actor)
        for item in rows:
            cid = item["cases"][0]
            case = row_for(db, cid)
            assessment = json.loads(case["current"] or "{}")
            room = db.execute("""SELECT r.id, COUNT(m.uid) AS members FROM relay_rooms r
                LEFT JOIN relay_members m ON m.room=r.id AND m.expires>?
                WHERE r.case_id=? AND r.incident_id=? AND r.ended IS NULL GROUP BY r.id""",
                (now, cid, item["incident_id"])).fetchone()
            score={"P1":80,"P2":60,"P3":35,"P4":10}.get(item["priority"],55)
            reasons=["Severity band "+item["priority"]]
            if item["review_due"] and not item["first_review"]:
                fraction=max(0,(now-item["received"])/max(1,item["review_due"]-item["received"]))
                score+=min(12,int(fraction*8))
                reasons.append("First review overdue" if fraction>=1 else "Time to first review considered")
            if len(item["cases"])>1:
                score+=min(5,len(item["cases"])-1)
                reasons.append("Linked citizen reports")
            if item["status"]=="escalated":
                score+=4
                reasons.append("Officer escalation")
            score=min(score,{"P4":29,"P3":59,"P2":79}.get(item["priority"],100))
            end=None
            if item["status"]=="verified":
                end=db.execute("""SELECT max(at) FROM triage_log WHERE action='status_updated'
                   AND json_extract(payload,'$.entity_id')=? AND json_extract(payload,'$.decision')='verified'""",
                   (item["incident_id"],)).fetchone()[0]
            item.update(priority_score=score,ranking_reasons=reasons,completed_at=end,
                        address=case["location_label"] or item["area"], pin=pin(case["location_label"]),
                        uncertain=bool(assessment.get("uncertainty") or not assessment or item["fallback"]),
                        members=room["members"] if room else 0, room_open=bool(room))
        return {"incidents": rows, "as_of": now}


@router.get("/{cid}")
def facts(cid: str, authorization: str = Header(default="")):
    actor = staff(authorization)
    with connection() as db:
        case = scoped(actor, row_for(db, cid))
        detail = ticket_detail(db, case, staff_view=True)
        history = db.execute("SELECT seq,at,actor,action FROM triage_log WHERE case_id=? ORDER BY seq", (cid,))
        from .oversight import reviews
        detail["parent_id"]=(db.execute("SELECT parent FROM child_tickets WHERE child=?",(cid,)).fetchone() or [None])[0]
        return {**detail, "verification":reviews(db,cid), "observations": reports(case["text"]), "audit": [dict(r) for r in history]}
