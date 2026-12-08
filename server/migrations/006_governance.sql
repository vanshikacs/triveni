CREATE TABLE IF NOT EXISTS child_tickets(
 child TEXT PRIMARY KEY REFERENCES triage_cases(id), parent TEXT NOT NULL REFERENCES triage_cases(id),
 ordinal INTEGER NOT NULL, UNIQUE(parent,ordinal), CHECK(child<>parent));
CREATE TABLE IF NOT EXISTS withdrawn_tickets(
 child TEXT PRIMARY KEY REFERENCES child_tickets(child), reason TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS active_child_tickets AS SELECT * FROM child_tickets
 WHERE child NOT IN (SELECT child FROM withdrawn_tickets);
CREATE TABLE IF NOT EXISTS verification_reviews(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL, actor TEXT NOT NULL,
 state TEXT NOT NULL, reason TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS verification_case ON verification_reviews(case_id,id);
CREATE TABLE IF NOT EXISTS image_fingerprints(
 evidence_id TEXT PRIMARY KEY REFERENCES case_evidence(id), case_id TEXT NOT NULL REFERENCES triage_cases(id),
 digest TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS matching_image_digest ON image_fingerprints(digest);
CREATE TABLE IF NOT EXISTS inspections(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), quarter TEXT NOT NULL, department TEXT NOT NULL,
 state TEXT NOT NULL, reason TEXT NOT NULL, findings TEXT, follow_up TEXT, created REAL NOT NULL, revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS notification_outbox(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), department TEXT,
 event TEXT NOT NULL, dedup TEXT NOT NULL UNIQUE, created REAL NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
 attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0, ack REAL, lease TEXT);
CREATE INDEX IF NOT EXISTS notification_pending ON notification_outbox(state,next_at);
CREATE TABLE IF NOT EXISTS channel_sessions(
 handle TEXT PRIMARY KEY, channel TEXT NOT NULL, state TEXT NOT NULL, draft TEXT NOT NULL DEFAULT '',
 case_id TEXT REFERENCES triage_cases(id), updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS channel_context(
 handle TEXT PRIMARY KEY REFERENCES channel_sessions(handle), location TEXT NOT NULL DEFAULT '',
 pending_photo BLOB, caption TEXT NOT NULL DEFAULT '', media_id TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS channel_events(
 handle TEXT NOT NULL REFERENCES channel_sessions(handle), event_id TEXT NOT NULL, reply TEXT NOT NULL,
 PRIMARY KEY(handle,event_id));
