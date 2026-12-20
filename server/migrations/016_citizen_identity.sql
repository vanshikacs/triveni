BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS citizen_identity (
    alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias),
    reference TEXT NOT NULL UNIQUE,
    registered_at REAL,
    recovery_hash TEXT
);
INSERT OR IGNORE INTO citizen_identity(alias,reference)
    SELECT alias,'CU-' || lower(hex(randomblob(12))) FROM citizen_accounts;
CREATE TRIGGER IF NOT EXISTS citizen_registration AFTER INSERT ON citizen_accounts
BEGIN
    INSERT INTO citizen_identity(alias,reference,registered_at)
    VALUES(NEW.alias,'CU-' || lower(hex(randomblob(12))),unixepoch());
END;
CREATE TABLE IF NOT EXISTS wallet_grants (
    session_hash TEXT NOT NULL REFERENCES citizen_sessions(hash) ON DELETE CASCADE,
    case_id TEXT NOT NULL REFERENCES citizen_wallet(case_id),
    token_hash TEXT NOT NULL UNIQUE,
    PRIMARY KEY(session_hash,case_id)
);
CREATE INDEX IF NOT EXISTS wallet_by_account ON citizen_wallet(alias,case_id);
CREATE INDEX IF NOT EXISTS citizen_session_expiry ON citizen_sessions(expires);
CREATE INDEX IF NOT EXISTS pending_analysis ON triage_cases(stage,lease_until,received)
    WHERE stage IN ('received','processing');
INSERT OR IGNORE INTO schema_versions VALUES(16,unixepoch());
COMMIT;
