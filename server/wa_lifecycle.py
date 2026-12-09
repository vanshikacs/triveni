"""Receipt-scoped messages for persisted complaint milestones."""
import json
import os
import re
import time

from .operations import DESKS, Feedback, record_feedback, work
from .cases import row_for


MESSAGES = {
    "registered": ("Your complaint is registered.", "आपकी शिकायत दर्ज है।"),
    "department_recommended": ("Department routing reviewed.", "विभाग का सुझाव दर्ज हुआ।"),
    "department_transferred": ("Your complaint has been transferred.", "आपकी शिकायत दूसरे विभाग को भेजी गई।"),
    "assignment_accepted": ("The department has acknowledged your complaint.", "विभाग ने आपकी शिकायत स्वीकार की।"),
    "officer_assigned": ("A responsible officer has been assigned.", "जिम्मेदार अधिकारी नियुक्त हुआ।"),
    "work_started": ("Work has started.", "काम शुरू हुआ।"),
    "status_updated": ("The department recorded a progress update.", "विभाग ने प्रगति दर्ज की।"),
    "department_update": ("The department posted an update.", "विभाग ने जानकारी दी।"),
    "staff_message": ("You have a private message in your receipt.", "आपकी रसीद में एक निजी संदेश है।"),
    "clarification_requested": ("The officer requested clarification. Open your receipt.", "अधिकारी ने जानकारी मांगी है। अपनी रसीद खोलें।"),
    "sla_review_reminder": ("The demonstration first-review deadline is approaching.", "डेमो की पहली समीक्षा का समय निकट है।"),
    "overdue_review": ("The demonstration first-review deadline has passed.", "डेमो की पहली समीक्षा का समय बीत गया।"),
    "sla_repair_reminder": ("The demonstration repair target is approaching.", "डेमो की मरम्मत का लक्ष्य समय निकट है।"),
    "overdue_repair": ("The repair is still open past the demonstration target.", "डेमो लक्ष्य समय बीत गया है और मरम्मत अभी जारी है।"),
    "issue_escalated": ("Your complaint was escalated for review.", "आपकी शिकायत उच्च समीक्षा के लिए भेजी गई।"),
    "emergency_escalated": ("Your complaint needs urgent review. For immediate danger call 112.", "आपकी शिकायत की तत्काल समीक्षा चाहिए। खतरे में 112 पर कॉल करें।"),
    "resolution_submitted": ("The department has reported a resolution.", "विभाग ने समाधान दर्ज किया।"),
    "feedback_requested": ("Is your issue resolved? Reply YES or NO.", "क्या समस्या हल हुई? हाँ या नहीं लिखें।"),
    "citizen_feedback_received": ("Your feedback was recorded.", "आपकी प्रतिक्रिया दर्ज हुई।"),
    "complaint_reopened": ("Your complaint was reopened for further work.", "आपकी शिकायत फिर से खोली गई।"),
    "complaint_closed": ("The repair was verified and the complaint is closed.", "मरम्मत की पुष्टि हुई और शिकायत बंद हुई।"),
    "complaint_rejected": ("A supervisor recorded a rejection. Review your receipt.", "पर्यवेक्षक ने शिकायत अस्वीकार की। अपनी रसीद देखें।"),
    "complaint_verified": ("Your report passed the intake review.", "आपकी शिकायत का प्रारंभिक सत्यापन हुआ।"),
}
REMINDERS = {"sla_review_reminder", "overdue_review", "sla_repair_reminder", "overdue_repair"}


def milestone(action, fields):
    decision = fields.get("decision")
    if action in {"received", "channel_registered"}:
        return "registered"
    if action == "department_recommended" and (fields.get("previous") or {}).get("department") == (decision or {}).get("department"):
        return None
    if action == "complaint_reopened" and fields.get("source") == "citizen-reported":
        # The feedback transaction emits the incident-wide status change for every affected receipt.
        return None
    if action == "status_updated":
        status = decision.get("status") if isinstance(decision, dict) else decision
        previous = fields.get("previous")
        if status == "in_progress" and isinstance(previous, dict) and previous.get("status") != status:
            return "work_started"
        return {"verified":"complaint_closed","reopened":"complaint_reopened","escalated":"issue_escalated"}.get(status, action)
    return action if action in MESSAGES else None


def body(db, job):
    event, cid = job["event"], job["case_id"]
    hi = job["language"] == "hi"
    text = MESSAGES.get(event, ("A complaint update is available.", "शिकायत पर अपडेट उपलब्ध है।"))[int(hi)]
    key = job["dedup"].split("/")[0]
    entry = db.execute("SELECT payload FROM triage_log WHERE seq=? AND case_id=?", (key, cid)).fetchone()
    fields = json.loads(entry[0]) if entry else {}
    decision = fields.get("decision")
    desk = (decision.get("department") or decision.get("suggested_department")) if isinstance(decision,dict) else decision
    if event in {"registered","department_recommended","department_transferred","assignment_accepted"}:
        if event == "registered":
            desk = json.loads(row_for(db,cid)["current"] or "{}").get("suggested_department")
        if isinstance(desk,str) and desk in DESKS:
            text += " " + DESKS[desk]["name"] + "."
    # Only include text explicitly published to citizens. Operational notes stay in the workspace.
    if event == "department_update":
        for ref in fields.get("evidence_refs", []):
            if ref.startswith("event:"):
                post = db.execute("""SELECT e.note FROM communication_posts p JOIN case_events e ON e.id=p.event_id
                    WHERE e.id=? AND p.channel='official' AND p.state='published'""", (ref[6:],)).fetchone()
                if post:
                    text += " " + post[0][:600]
                    break
    return f"TRIVENI · {cid}\n{text}"


def stale(db, job):
    if job["event"] not in REMINDERS | {"feedback_requested"}:
        return False
    w = work(db, row_for(db,job["case_id"])["incident_id"])
    if job["event"] == "feedback_requested":
        p = db.execute("SELECT incident_id,cycle FROM wa_feedback_prompts WHERE job_id=?", (job["id"],)).fetchone()
        if not p or p["incident_id"] != w["incident_id"] or p["cycle"] != w["cycle"] or w["status"] != "awaiting_feedback":
            return True
        return bool(db.execute("SELECT 1 FROM case_feedback WHERE case_id=? AND incident_id=? AND cycle=?",
                               (job["case_id"],p["incident_id"],p["cycle"])).fetchone())
    if w["status"] in {"verified","rejected","awaiting_feedback"}:
        return True
    entry=db.execute("SELECT json_extract(payload,'$.decision.demo_due') FROM triage_log WHERE seq=? AND case_id=?",
                     (job["dedup"].split("/")[0],job["case_id"])).fetchone()
    if entry and entry[0] and job["event"].startswith("sla_") and time.time()>=entry[0]:
        return True
    interval=max(1,int(os.getenv("TRIVENI_REMINDER_HOURS") or 24))*3600
    if job["event"].startswith("overdue_") and time.time()-job["created"]>=interval:
        return True
    return job["event"] in {"sla_review_reminder","overdue_review"} and bool(w["first_review"])


def delivery_history(db, cid, configured):
    rows = db.execute("""SELECT event,state,created FROM wa_jobs WHERE case_id=? AND event!='reply'
                         ORDER BY id DESC LIMIT 40""", (cid,))
    return [dict(row, state="channel_unavailable" if row["state"]=="queued" and not configured else row["state"])
            for row in rows]


async def approved_template(client, mode, event):
    # Sandbox templates cover appointments, orders and authentication, not civic complaint updates.
    if mode != "production" or event == "reply":
        return None
    name = "TWILIO_WHATSAPP_REMINDER_TEMPLATE_SID" if event in REMINDERS else "TWILIO_WHATSAPP_UPDATE_TEMPLATE_SID"
    sid = os.getenv(name, "")
    if not re.fullmatch(r"HX[0-9a-fA-F]{32}", sid):
        return None
    account = os.environ["TWILIO_ACCOUNT_SID"]
    resource = f"https://content.twilio.com/v1/Content/{sid}"
    auth = (account,os.environ["TWILIO_AUTH_TOKEN"])
    response = await client.get(resource+"/ApprovalRequests",auth=auth)
    if response.status_code == 429 or response.status_code >= 500:
        response.raise_for_status()
    if response.is_success:
        data = response.json()
        wa = data.get("whatsapp") or {}
        if (data.get("sid")==sid and data.get("account_sid")==account and wa.get("status")=="approved"
                and wa.get("category")=="UTILITY" and wa.get("content_type")=="twilio/text"):
            content=await client.get(resource,auth=auth)
            if content.status_code==429 or content.status_code>=500:content.raise_for_status()
            if content.is_success:
                template=content.json()
                text=template.get("types",{}).get("twilio/text",{}).get("body","")
                if template.get("sid")==sid and set(re.findall(r"\{\{([^}]+)\}\}",text))=={"1"}:
                    return sid
    return None


def feedback_reply(db, handle, text, confirming_intake):
    """Select only a sent prompt for this verified sender, current incident and repair cycle."""
    vote = re.fullmatch(r"(yes|no|हाँ|हां|नहीं|haan|nahi)(?:\s+(TC-[0-9a-f]{32})|,\s*(problem solved|still unresolved))?[.!।]?", text.strip(), re.I)
    rating = re.fullmatch(r"([1-5])(?:\s+(.*))?", text.strip(), re.S)
    if not (vote or rating) or (confirming_intake and not (vote and vote[2])):
        return None
    rows = db.execute("""SELECT p.*,j.case_id FROM wa_feedback_prompts p JOIN wa_jobs j ON j.id=p.job_id
        JOIN wa_case_links l ON l.case_id=j.case_id AND l.handle=j.handle
        JOIN wa_subscriptions s ON s.handle=j.handle
        JOIN triage_cases c ON c.id=j.case_id AND c.incident_id=p.incident_id
        JOIN incident_work w ON w.incident_id=p.incident_id AND w.cycle=p.cycle
        WHERE j.handle=? AND l.enabled AND s.opted_in AND w.status IN ('awaiting_feedback','reopened')
        AND j.state IN ('accepted','provider_sending','sent','delivered','read')
        AND NOT EXISTS(SELECT 1 FROM case_feedback f WHERE f.case_id=c.id AND f.incident_id=w.incident_id AND f.cycle=w.cycle)
        ORDER BY j.id DESC""", (handle,)).fetchall()
    if vote and vote[2]:
        rows = [r for r in rows if r["case_id"].lower()==vote[2].lower()]
        if not rows:
            return "No open feedback request for that receipt.", None
    if rating:
        rows = [r for r in rows if r["answer"]]
    if not rows:
        return None
    if len(rows)>1:
        return "Reply YES or NO followed by the case ID: " + ", ".join(r["case_id"] for r in rows), None
    p = rows[0]
    if vote:
        outcome = "disputed" if vote[1].casefold() in {"no","नहीं","nahi"} else "confirmed"
        if vote[3] and ((vote[3].casefold()=="problem solved")!=(outcome=="confirmed")):
            return "Please clarify: reply YES if resolved, or NO if it still needs repair.", p["case_id"]
        db.execute("UPDATE wa_feedback_prompts SET answer=NULL WHERE job_id IN (SELECT id FROM wa_jobs WHERE handle=?)",(handle,))
        db.execute("UPDATE wa_feedback_prompts SET answer=? WHERE job_id=?", (outcome,p["job_id"]))
        return (p["case_id"] + " · Reply with your rating (1–5). अंक 1–5 लिखें।" +
                (" Include what still needs repair. बाकी समस्या भी लिखें।" if outcome=="disputed" else "")), p["case_id"]
    note = (rating[2] or "").strip()
    if p["answer"]=="disputed" and len(note)<3:
        return "Send your rating and a short description of what still needs repair.", p["case_id"]
    record_feedback(db,row_for(db,p["case_id"]),Feedback(cycle=p["cycle"],outcome=p["answer"],rating=int(rating[1]),note=note[:600]))
    db.execute("UPDATE wa_feedback_prompts SET answer=NULL WHERE job_id=?", (p["job_id"],))
    return "Feedback recorded · प्रतिक्रिया दर्ज हुई। " + p["case_id"], p["case_id"]
