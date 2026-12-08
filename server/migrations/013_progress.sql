BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS wa_questions(handle TEXT PRIMARY KEY REFERENCES wa_subscriptions(handle),question TEXT,answers TEXT NOT NULL DEFAULT '[]',original TEXT NOT NULL DEFAULT '',answer_sid TEXT,reply_sid TEXT,reply TEXT);
CREATE TABLE IF NOT EXISTS summary_notices(notice_id INTEGER PRIMARY KEY REFERENCES notification_outbox(id),snapshot TEXT NOT NULL);
INSERT OR IGNORE INTO schema_versions VALUES(13,unixepoch());
COMMIT;
