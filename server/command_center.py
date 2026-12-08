"""Read models for the command center, using the same district and desk scope as the inbox."""
import json
import time

from fastapi import APIRouter, Header
from .cases import connection, row_for, staff, scoped
from .governance import inbox
from .observations import pin, reports, affected_count
from .operations import ticket_detail

router = APIRouter(prefix="/api/officer/command-center")


@router.get("")
def overview(authorization: str = Header(default="")):
    actor = staff(authorization)
    now = time.time()
    with connection() as db:
        rows = inbox(db, actor)
        from collections import Counter
        counts=Counter((r["location_id"],r["category"]) for r in rows if r["location_id"] and r["category"] and r["received"]>=now-90*86400)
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
            prior=counts.get((item["location_id"],item["category"]),0)-int(item["received"]>=now-90*86400)
            if prior>0:
                score+=min(3,prior)
                reasons.append(f"{prior} other incidents in this area and category in 90 days")
            row_ids=item["cases"]
            peer_rows=[case]+[row_for(db,linked) for linked in row_ids[1:]]
            count=max((affected_count(x["text"]) or 0 for x in peer_rows),default=0)
            if count:
                score+=min(4,count)
                reasons.append(f"{count} people reported in a single observation")
            checked=db.execute("""SELECT 1 FROM case_shared_evidence WHERE case_id=?
                                   UNION ALL SELECT 1 FROM case_recognition WHERE case_id=? LIMIT 1""",(cid,cid)).fetchone()
            if checked:
                score+=2
                reasons.append("Reviewed supporting evidence")
            if item["status"]=="escalated":
                score+=4
                reasons.append("Officer escalation")
            score=min(score,{"P4":29,"P3":59,"P2":79}.get(item["priority"],100))
            end=None
            if item["status"]=="verified":
                end=db.execute("""SELECT max(at) FROM triage_log WHERE action='status_updated'
                   AND json_extract(payload,'$.entity_id')=? AND json_extract(payload,'$.decision')='verified'""",
                   (item["incident_id"],)).fetchone()[0]
            ack=db.execute("SELECT min(at) FROM case_events WHERE case_id=? AND kind='assignment_accepted'",(cid,)).fetchone()[0]
            located=next((x for x in peer_rows if pin(x["location_label"])),case)
            collision=any("road_collision" in json.loads(x["safety"]) for x in peer_rows)
            item.update(map_category="accident" if collision else ("medical emergency" if item["priority"]=="P1" and item["category"]=="health" else item["category"]),
                        acknowledged_at=ack,acknowledgement_minutes=round(max(0,ack-item["received"])/60) if ack else None,
                        age_minutes=int(max(0,now-item["received"])/60),review_remaining_minutes=int((item["review_due"]-now)//60) if item["review_due"] else None,
                        priority_score=score,ranking_reasons=reasons,completed_at=end,
                        address=located["location_label"] or item["area"], pin=pin(located["location_label"]),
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
