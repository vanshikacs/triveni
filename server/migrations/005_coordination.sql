CREATE TABLE IF NOT EXISTS staff_sessions(
 hash TEXT PRIMARY KEY, actor TEXT NOT NULL, credential_digest TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS assistance(
 id TEXT PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES triage_incidents(id), case_id TEXT NOT NULL REFERENCES triage_cases(id),
 department TEXT NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL,
 UNIQUE(incident_id,department));
CREATE TABLE IF NOT EXISTS relay_rooms(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 opened REAL NOT NULL, ended REAL);
CREATE UNIQUE INDEX IF NOT EXISTS relay_one_open ON relay_rooms(case_id) WHERE ended IS NULL;
CREATE TABLE IF NOT EXISTS relay_members(
 room TEXT NOT NULL REFERENCES relay_rooms(id), uid INTEGER NOT NULL, actor TEXT NOT NULL,
 token_hash TEXT NOT NULL, expires REAL NOT NULL, PRIMARY KEY(room,actor), UNIQUE(room,uid));
CREATE TABLE IF NOT EXISTS relay_facts(
 id INTEGER PRIMARY KEY, room TEXT NOT NULL REFERENCES relay_rooms(id), at REAL NOT NULL,
 actor TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL, reason TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS assistance_desk ON assistance(department,state);
CREATE TABLE IF NOT EXISTS responder_positions(actor TEXT PRIMARY KEY,incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 lat REAL NOT NULL,lon REAL NOT NULL,accuracy_m REAL NOT NULL,expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS relay_agents(room TEXT NOT NULL REFERENCES relay_rooms(id),uid INTEGER NOT NULL,
 request_key TEXT NOT NULL,session TEXT,state TEXT NOT NULL,expires REAL NOT NULL,PRIMARY KEY(room,uid));
INSERT OR IGNORE INTO schema_versions VALUES(5,unixepoch());
CREATE TABLE IF NOT EXISTS citizen_accounts(alias TEXT PRIMARY KEY,salt BLOB NOT NULL,verification BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS citizen_sessions(hash TEXT PRIMARY KEY,alias TEXT NOT NULL REFERENCES citizen_accounts(alias),expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS citizen_wallet(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),alias TEXT NOT NULL REFERENCES citizen_accounts(alias),recovery_hash TEXT);
