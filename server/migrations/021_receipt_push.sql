BEGIN IMMEDIATE;
CREATE TABLE receipt_push_devices(
 endpoint TEXT PRIMARY KEY REFERENCES local_push_devices(endpoint) ON DELETE CASCADE);
CREATE TABLE receipt_push_jobs(
 event INTEGER NOT NULL REFERENCES triage_log(seq),
 alias TEXT NOT NULL REFERENCES citizen_accounts(alias),
 endpoint TEXT NOT NULL REFERENCES receipt_push_devices(endpoint) ON DELETE CASCADE,
 state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0,
 PRIMARY KEY(event,endpoint));
CREATE INDEX receipt_push_pending ON receipt_push_jobs(state,next_at);
INSERT INTO schema_versions VALUES(21,unixepoch());
COMMIT;
