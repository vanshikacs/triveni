BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS citizen_preferences (
 alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias),
 preferences TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS communication_media (
 event_id INTEGER PRIMARY KEY REFERENCES case_events(id),
 mime TEXT NOT NULL, content BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS message_receipts (
 case_id TEXT NOT NULL, actor TEXT NOT NULL, request_id TEXT NOT NULL,
 fingerprint TEXT NOT NULL, event_id INTEGER NOT NULL REFERENCES case_events(id),
 PRIMARY KEY(case_id,actor,request_id)
);
CREATE TABLE IF NOT EXISTS technical_reports (
 id TEXT PRIMARY KEY, created REAL NOT NULL, component TEXT NOT NULL, description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS citizen_avatars (
 alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias), image BLOB NOT NULL
);
INSERT OR IGNORE INTO schema_versions VALUES(8,unixepoch());
COMMIT;
