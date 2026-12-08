BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS required_assistance(request_id TEXT PRIMARY KEY REFERENCES assistance(id),due REAL,state TEXT NOT NULL DEFAULT 'open');
CREATE TABLE IF NOT EXISTS intake_answers(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),answers TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS incident_briefs(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), version INTEGER NOT NULL,
 fingerprint TEXT NOT NULL, created REAL NOT NULL, snapshot TEXT NOT NULL, pdf BLOB,
 UNIQUE(case_id,version));
CREATE TABLE IF NOT EXISTS notice_briefs(notice_id INTEGER PRIMARY KEY REFERENCES notification_outbox(id),brief_id INTEGER NOT NULL REFERENCES incident_briefs(id));
CREATE TABLE IF NOT EXISTS notice_cursors(actor TEXT NOT NULL,case_id TEXT NOT NULL,last_seq INTEGER NOT NULL,
 PRIMARY KEY(actor,case_id));
CREATE TABLE IF NOT EXISTS wa_subscriptions(handle TEXT PRIMARY KEY,address_cipher BLOB NOT NULL,
 opted_in INTEGER NOT NULL DEFAULT 0,last_inbound REAL NOT NULL,language TEXT NOT NULL DEFAULT 'en');
CREATE TABLE IF NOT EXISTS wa_jobs(id INTEGER PRIMARY KEY,handle TEXT NOT NULL,case_id TEXT NOT NULL,
 event TEXT NOT NULL,dedup TEXT UNIQUE NOT NULL,created REAL NOT NULL,state TEXT NOT NULL DEFAULT 'queued',
 attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0,sid TEXT UNIQUE,lease TEXT,reply_cipher BLOB);
CREATE TABLE IF NOT EXISTS wa_inbound(sid TEXT PRIMARY KEY,handle TEXT NOT NULL,received REAL NOT NULL,
 payload TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'queued',attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS wa_jobs_ready ON wa_jobs(state,next_at);
INSERT OR IGNORE INTO schema_versions VALUES(11,unixepoch());
COMMIT;
