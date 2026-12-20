BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS staff_profiles(
    actor TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    department TEXT,
    location_ids TEXT CHECK(location_ids IS NULL OR json_valid(location_ids)),
    enabled INTEGER NOT NULL CHECK(enabled IN (0,1))
);
INSERT OR IGNORE INTO schema_versions VALUES(18,unixepoch());
COMMIT;
