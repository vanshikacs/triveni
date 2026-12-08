CREATE TABLE IF NOT EXISTS communication_posts(
 event_id INTEGER PRIMARY KEY REFERENCES case_events(id), incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 channel TEXT NOT NULL CHECK(channel IN ('official','community','private')), state TEXT NOT NULL,
 published_text TEXT, author_desk TEXT, reviewed_by TEXT);
CREATE INDEX IF NOT EXISTS communication_thread ON communication_posts(incident_id,channel,event_id);
CREATE TABLE IF NOT EXISTS communication_reads(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), reader TEXT NOT NULL, channel TEXT NOT NULL,
 through_event INTEGER NOT NULL, PRIMARY KEY(case_id,reader,channel));
CREATE TABLE IF NOT EXISTS case_credits(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), kind TEXT NOT NULL, points INTEGER NOT NULL,
 at REAL NOT NULL, PRIMARY KEY(case_id,kind));
CREATE TABLE IF NOT EXISTS feedback_reviews(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), incident_id TEXT NOT NULL, cycle INTEGER NOT NULL,
 outcome TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', reviewed_by TEXT, example TEXT,
 PRIMARY KEY(case_id,incident_id,cycle));
CREATE TABLE IF NOT EXISTS responder_updates(
 id INTEGER PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES triage_incidents(id), department TEXT NOT NULL,
 state TEXT NOT NULL, event_id INTEGER NOT NULL REFERENCES case_events(id));
CREATE INDEX IF NOT EXISTS responder_state ON responder_updates(incident_id,department,id);
INSERT OR IGNORE INTO feedback_reviews(case_id,incident_id,cycle,outcome)
 SELECT case_id,incident_id,cycle,outcome FROM case_feedback;
CREATE VIEW IF NOT EXISTS eligible_case_recognition AS
 SELECT r.* FROM case_recognition r JOIN triage_cases c ON c.id=r.case_id
 JOIN incident_work w ON w.incident_id=c.incident_id
 WHERE w.status='verified' AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
 AND coalesce((SELECT v.state FROM verification_reviews v WHERE v.case_id=c.id ORDER BY id DESC LIMIT 1),'genuine')='genuine';
INSERT OR IGNORE INTO schema_versions VALUES(7,unixepoch());
