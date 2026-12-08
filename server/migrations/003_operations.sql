CREATE TABLE IF NOT EXISTS schema_versions(version INTEGER PRIMARY KEY, applied REAL NOT NULL);
CREATE TABLE IF NOT EXISTS incident_work(
 incident_id TEXT PRIMARY KEY REFERENCES triage_incidents(id),
 status TEXT NOT NULL DEFAULT 'new', assignee TEXT, first_review REAL,
 cycle INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS case_events(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL,
 actor TEXT NOT NULL, kind TEXT NOT NULL, note TEXT NOT NULL, original_language TEXT,
 translation TEXT, translation_language TEXT);
CREATE INDEX IF NOT EXISTS case_events_owner ON case_events(case_id,id);
CREATE TABLE IF NOT EXISTS case_evidence(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL,
 actor TEXT NOT NULL, caption TEXT NOT NULL, jpeg BLOB,
 incident_id TEXT REFERENCES triage_incidents(id), cycle INTEGER);
CREATE INDEX IF NOT EXISTS evidence_owner ON case_evidence(case_id);
CREATE TABLE IF NOT EXISTS case_feedback(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id),
 incident_id TEXT NOT NULL REFERENCES triage_incidents(id), cycle INTEGER NOT NULL, at REAL NOT NULL,
 outcome TEXT NOT NULL, rating INTEGER NOT NULL, note TEXT NOT NULL, UNIQUE(case_id,incident_id,cycle));
CREATE TABLE IF NOT EXISTS case_recognition(
 case_id TEXT PRIMARY KEY REFERENCES triage_cases(id), evidence_id TEXT NOT NULL REFERENCES case_evidence(id),
 approved REAL NOT NULL, points INTEGER NOT NULL, public INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS routing_changes(
 version INTEGER PRIMARY KEY, example_seq INTEGER NOT NULL UNIQUE REFERENCES triage_examples(decision_seq),
 status TEXT NOT NULL, proposed_by TEXT NOT NULL, approved_by TEXT, created REAL NOT NULL);
INSERT OR IGNORE INTO schema_versions VALUES(3,unixepoch());
CREATE INDEX IF NOT EXISTS triage_incident_members ON triage_cases(incident_id,received);
CREATE INDEX IF NOT EXISTS feedback_incident_cycle ON case_feedback(incident_id,cycle);
CREATE INDEX IF NOT EXISTS evidence_incident_cycle ON case_evidence(incident_id,cycle);
CREATE TABLE IF NOT EXISTS case_shared_evidence(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), evidence_id TEXT NOT NULL REFERENCES case_evidence(id),
 PRIMARY KEY(case_id,evidence_id));
INSERT OR IGNORE INTO case_shared_evidence
 SELECT l.case_id,e.id FROM triage_log l JOIN json_each(l.payload,'$.evidence_refs') ref
 JOIN case_evidence e ON e.id=ref.value AND e.incident_id IS NOT NULL
 WHERE l.action='resolution_submitted' AND NOT EXISTS(SELECT 1 FROM schema_versions WHERE version=4);
INSERT OR IGNORE INTO schema_versions VALUES(4,unixepoch());
