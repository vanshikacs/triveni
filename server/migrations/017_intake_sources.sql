BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS intake_sources(
    case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),
    channel TEXT NOT NULL CHECK(channel IN ('web','whatsapp','telephone','api')),
    method TEXT NOT NULL CHECK(method IN ('text','dictation','recording','channel')),
    preferred_language TEXT,
    location_source TEXT NOT NULL,
    original_transcript TEXT,
    audio_event INTEGER UNIQUE REFERENCES communication_media(event_id),
    fingerprint TEXT NOT NULL
);
INSERT OR IGNORE INTO schema_versions VALUES(17,unixepoch());
COMMIT;
