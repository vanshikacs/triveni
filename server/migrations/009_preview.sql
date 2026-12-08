CREATE TABLE IF NOT EXISTS intake_previews(
 id TEXT PRIMARY KEY, owner_hash TEXT NOT NULL, payload TEXT NOT NULL,
 expires REAL NOT NULL, lease_until REAL NOT NULL, result TEXT
);
CREATE INDEX IF NOT EXISTS preview_expiry ON intake_previews(expires);
CREATE TABLE IF NOT EXISTS contribution_reviews(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 cycle INTEGER NOT NULL, revision INTEGER NOT NULL, reviewed REAL NOT NULL, actor TEXT NOT NULL,
 usefulness INTEGER NOT NULL, accuracy INTEGER NOT NULL, assistance INTEGER NOT NULL, participation INTEGER NOT NULL,
 reason TEXT NOT NULL, PRIMARY KEY(case_id,incident_id,cycle)
);
INSERT OR IGNORE INTO schema_versions VALUES(9,unixepoch());
