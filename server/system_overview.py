"""State administrator's read-only, redacted view of the operational database."""
import os

from fastapi import APIRouter, Header, HTTPException, Query
from .cases import connection, staff
from .model import settings
from .whatsapp_config import mode as whatsapp_mode
from .web_push import public_key

router = APIRouter(prefix="/api/state/database", tags=["Database overview"])

# The unit of intake is an original receipt. A split receipt has several work items.
WORK_ITEMS = """
    SELECT COALESCE(t.parent,c.id) AS complaint,c.id,c.incident_id,
           COALESCE(w.status,'new') AS work_status,
           CASE WHEN w.status IN ('verified','awaiting_feedback') THEN COALESCE(f.outcome,w.status)
                ELSE COALESCE(w.status,'new') END AS individual_status,
           json_extract(c.current,'$.suggested_department') AS department
    FROM triage_cases c
    LEFT JOIN active_child_tickets t ON t.child=c.id
    LEFT JOIN incident_work w ON w.incident_id=c.incident_id
    LEFT JOIN case_feedback f ON f.case_id=c.id AND f.incident_id=c.incident_id AND f.cycle=w.cycle
    WHERE c.id NOT IN (SELECT parent FROM active_child_tickets)
      AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
"""

@router.get("")
def overview(authorization: str = Header(default="")):
    staff(authorization, reviewer=True)
    with connection() as db:
        totals = dict(db.execute(f"""WITH items AS ({WORK_ITEMS}), receipts AS (
                SELECT complaint,
                       CASE WHEN max(id<>complaint) THEN min(work_status='verified')
                            ELSE min(individual_status IN ('verified','confirmed')) END AS resolved,
                       CASE WHEN max(id<>complaint) THEN 0 ELSE min(work_status='rejected') END AS rejected
                FROM items GROUP BY complaint)
            SELECT (SELECT count(*) FROM citizen_accounts) AS registered_citizens,
                   count(*) AS complaints, COALESCE(sum(resolved),0) AS resolved_complaints,
                   COALESCE(sum(rejected),0) AS rejected_complaints,
                   count(*)-COALESCE(sum(resolved+rejected),0) AS pending_complaints,
                   (SELECT count(DISTINCT incident_id) FROM items) AS incidents,
                   (SELECT count(*) FROM items) AS current_case_incident_links,
                   (SELECT count(*) FROM citizen_wallet) AS account_linked_receipts
            FROM receipts""").fetchone())
        totals.update(dict(db.execute("""SELECT count(*) AS configured_staff_accounts,
            count(CASE WHEN role IN ('department_officer','department_supervisor') THEN 1 END) AS department_accounts
            FROM staff_profiles WHERE enabled=1""").fetchone()))
        recent = [dict(r) for r in db.execute(
            "SELECT seq,case_id,at,action FROM triage_log ORDER BY seq DESC LIMIT 20")]
        citizens = [dict(r) for r in db.execute("""SELECT i.reference,i.registered_at,count(w.case_id) AS receipts
            FROM citizen_identity i LEFT JOIN citizen_wallet w ON w.alias=i.alias GROUP BY i.alias
            ORDER BY i.registered_at DESC,i.rowid DESC LIMIT 10""")]
        schema = db.execute("SELECT max(version) FROM schema_versions").fetchone()[0]
        totals.update(dict(db.execute("""SELECT (SELECT count(*) FROM intake_photos) intake_photos,
            (SELECT count(*) FROM local_issues WHERE visible=1) published_local_issues,
            (SELECT count(*) FROM local_contributions WHERE state!='withdrawn') community_observations,
            (SELECT count(*) FROM local_preferences WHERE enabled=1) subscribed_citizens,
            (SELECT count(*) FROM local_notices) local_notifications""").fetchone()))
        delivery = {
            "whatsapp_jobs": dict(db.execute("SELECT state,count(*) FROM wa_jobs GROUP BY state")),
            "department_notices": dict(db.execute("SELECT state,count(*) FROM notification_outbox GROUP BY state")),
            "last_whatsapp_inbound": db.execute("SELECT max(received) FROM wa_inbound").fetchone()[0],
        }
        media=db.execute("""SELECT (SELECT count(*) FROM intake_photos WHERE length(original)>0) AS stored_photos,
            (SELECT count(*) FROM communication_media WHERE mime LIKE 'audio/%' AND length(content)>0) AS stored_audio,
            (SELECT count(*) FROM sqlite_schema WHERE name IN ('intake_photos','communication_media') AND type='table') AS media_tables""").fetchone()
    return {"totals":totals,"schema_version":schema,"database":"Connected","events":recent,"registrations":citizens,"delivery":delivery,
            "attachment_storage":dict(media),
            "configuration":{"WhatsApp":whatsapp_mode(),"AI":"Configured" if settings()[1] else "Rules fallback",
                "Visual assessment":vision_configuration(),
                "Browser push":"Configured" if public_key() else "Unconfigured",
                "Email":"Configured" if os.getenv("TRIVENI_SMTP_HOST") and os.getenv("TRIVENI_SMTP_FROM") else "Unconfigured",
                "Video":"Configured" if os.getenv("AGORA_APP_ID") and os.getenv("AGORA_APP_CERTIFICATE") else "Unconfigured"}}

@router.get("/receipt")
def relationship(case_id: str = Query(pattern=r"^TC-[0-9a-f]{32}$"), authorization: str = Header(default="")):
    staff(authorization, reviewer=True)
    with connection() as db:
        row = db.execute("""SELECT c.id,COALESCE(t.parent,c.id) AS complaint,i.reference AS citizen,c.received
            FROM triage_cases c LEFT JOIN child_tickets t ON t.child=c.id
            LEFT JOIN citizen_wallet w ON w.case_id=COALESCE(t.parent,c.id)
            LEFT JOIN citizen_identity i ON w.alias=i.alias WHERE c.id=?""",(case_id,)).fetchone()
        if not row:
            raise HTTPException(404,"Receipt unavailable.")
        items = [dict(r) for r in db.execute(f"SELECT * FROM ({WORK_ITEMS}) WHERE complaint=?",(row["complaint"],))]
        history = [dict(r) for r in db.execute("""SELECT seq,case_id,at,action,
            json_extract(payload,'$.previous.status') AS previous_status,
            json_extract(payload,'$.decision.status') AS new_status,
            json_extract(payload,'$.decision.department') AS department FROM triage_log
            WHERE case_id=? OR case_id IN (SELECT child FROM child_tickets WHERE parent=?)
            ORDER BY seq DESC LIMIT 50""",(row["complaint"],row["complaint"]))]
        feedback = [dict(r) for r in db.execute("""SELECT case_id,incident_id,cycle,outcome,at FROM case_feedback
            WHERE case_id=? OR case_id IN (SELECT child FROM child_tickets WHERE parent=?) ORDER BY id DESC LIMIT 50""",
            (row["complaint"],row["complaint"]))]
        photo=db.execute("""SELECT p.evidence_id,p.mime,length(p.original) bytes,a.state analysis,a.model,a.observations
                FROM intake_photos p LEFT JOIN photo_assessments a ON a.case_id=p.case_id WHERE p.case_id=?""",(case_id,)).fetchone()
        community=[dict(r) for r in db.execute("""SELECT i.id issue,k.id contribution,u.reference participant,k.kind,k.state,k.revision
            FROM local_issues i LEFT JOIN local_contributions k ON k.issue=i.id LEFT JOIN citizen_identity u ON u.alias=k.alias
            WHERE i.case_id=? ORDER BY k.id DESC LIMIT 100""",(case_id,))]
        notices=[dict(r) for r in db.execute("""SELECT n.id,n.action,n.seen,u.reference recipient FROM local_notices n
            JOIN citizen_identity u ON n.alias=u.alias JOIN local_issues i ON n.issue=i.id WHERE i.case_id=?
            ORDER BY n.id DESC LIMIT 100""",(case_id,))]
        decision=db.execute("""SELECT json_extract(current,'$.category') category,json_extract(current,'$.urgency') urgency,
            json_extract(current,'$.suggested_department') suggested_department,json_extract(run_info,'$.fallback') fallback,
            json_extract(run_info,'$.provider_error_code') provider_error_code
            FROM triage_cases WHERE id=?""",(case_id,)).fetchone()
        pushes=[dict(r) for r in db.execute("""SELECT 'locality' audience,n.event,j.state,count(*) devices
            FROM local_push_jobs j JOIN local_notices n ON j.notice=n.id JOIN local_issues i ON i.id=n.issue
            WHERE i.case_id=? GROUP BY n.event,j.state UNION ALL SELECT 'receipt owner',j.event,j.state,count(*)
            FROM receipt_push_jobs j JOIN triage_log l ON l.seq=j.event WHERE l.case_id=?
            OR l.case_id IN (SELECT child FROM child_tickets WHERE parent=?) GROUP BY j.event,j.state""",(case_id,case_id,case_id))]
    return {**dict(row),"items":items,"history":history,"feedback":feedback,"intake_photo":dict(photo) if photo else None,
            "assessment":dict(decision),"community":community,"local_notices":notices,"push_events":pushes}


def vision_configuration():
    if os.getenv("TRIVENI_VISION_ENABLED")=="1":
        if os.getenv("TRIVENI_VISION_PROVIDER")=="blip_local":
            from .local_vision import configured
            return "Offline BLIP configured" if configured() else "Offline model files missing"
        if settings()[1]:
            return "Provider enabled"
    return "Officer review"
