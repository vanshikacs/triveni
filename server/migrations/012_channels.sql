BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS wa_case_links(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),handle TEXT NOT NULL REFERENCES wa_subscriptions(handle),enabled INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS wa_pairing(code_hash TEXT PRIMARY KEY,case_id TEXT NOT NULL REFERENCES triage_cases(id),purpose TEXT NOT NULL,handle TEXT,expires REAL NOT NULL);
CREATE INDEX IF NOT EXISTS wa_pairing_expiry ON wa_pairing(expires);
CREATE TABLE IF NOT EXISTS demo_showcase(slug TEXT PRIMARY KEY,title TEXT NOT NULL,case_id TEXT NOT NULL UNIQUE REFERENCES triage_cases(id));
INSERT OR IGNORE INTO schema_versions VALUES(12,unixepoch());
COMMIT;
