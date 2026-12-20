BEGIN IMMEDIATE;
CREATE TABLE local_preferences(
 alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias), locality TEXT NOT NULL,
 enabled INTEGER NOT NULL CHECK(enabled IN (0,1)));
CREATE INDEX local_subscribers ON local_preferences(locality,enabled);
CREATE TABLE local_issues(
 case_id TEXT PRIMARY KEY REFERENCES triage_cases(id), id TEXT NOT NULL UNIQUE,
 locality TEXT, category TEXT, visible INTEGER NOT NULL DEFAULT 0,
 photo_approved INTEGER NOT NULL DEFAULT 0, held INTEGER NOT NULL DEFAULT 0);
CREATE TABLE intake_photos(
 case_id TEXT PRIMARY KEY REFERENCES triage_cases(id), evidence_id TEXT NOT NULL UNIQUE REFERENCES case_evidence(id),
 mime TEXT NOT NULL, original BLOB NOT NULL, digest TEXT NOT NULL);
CREATE TABLE photo_assessments(
 case_id TEXT PRIMARY KEY REFERENCES intake_photos(case_id), state TEXT NOT NULL, model TEXT, observations TEXT NOT NULL);
CREATE TABLE local_contributions(
 id INTEGER PRIMARY KEY, issue TEXT NOT NULL REFERENCES local_issues(id),
 alias TEXT NOT NULL REFERENCES citizen_accounts(alias), kind TEXT NOT NULL CHECK(kind IN ('observed','information','dispute','unsure')),
 comment TEXT NOT NULL, photo BLOB, state TEXT NOT NULL CHECK(state IN ('pending','reviewed','flagged','withdrawn')),
 updated REAL NOT NULL, created REAL NOT NULL, revision INTEGER NOT NULL, UNIQUE(issue,alias));
CREATE INDEX local_activity_by_author ON local_contributions(alias,updated);
CREATE TABLE local_notices(
 id INTEGER PRIMARY KEY, alias TEXT NOT NULL REFERENCES citizen_accounts(alias),
 issue TEXT NOT NULL REFERENCES local_issues(id), locality TEXT NOT NULL, action TEXT NOT NULL,
 event INTEGER NOT NULL REFERENCES triage_log(seq), created REAL NOT NULL, seen INTEGER NOT NULL DEFAULT 0,
 UNIQUE(alias,issue,event));
CREATE INDEX local_inbox ON local_notices(alias,id);
CREATE TABLE local_push_devices(
 endpoint TEXT PRIMARY KEY, session TEXT NOT NULL REFERENCES citizen_sessions(hash) ON DELETE CASCADE, keys_json TEXT NOT NULL);
CREATE TABLE local_push_jobs(
 notice INTEGER NOT NULL REFERENCES local_notices(id), endpoint TEXT NOT NULL REFERENCES local_push_devices(endpoint) ON DELETE CASCADE,
 state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0, PRIMARY KEY(notice,endpoint));
CREATE INDEX local_push_pending ON local_push_jobs(state,next_at);
INSERT INTO schema_versions VALUES(19,unixepoch());
COMMIT;
