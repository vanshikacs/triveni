BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS wa_case_sources(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),original TEXT NOT NULL,web_hash TEXT);
INSERT OR IGNORE INTO schema_versions VALUES(14,unixepoch());
COMMIT;
