BEGIN IMMEDIATE;
DROP VIEW IF EXISTS eligible_case_recognition;
CREATE VIEW IF NOT EXISTS eligible_case_recognition AS
 SELECT r.* FROM case_recognition r JOIN triage_cases c ON c.id=r.case_id
 JOIN incident_work w ON w.incident_id=c.incident_id
 WHERE w.status='verified' AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
 AND coalesce((SELECT v.state FROM verification_reviews v WHERE v.case_id=c.id AND v.state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1),'genuine')='genuine';
CREATE INDEX IF NOT EXISTS case_events_summary ON case_events(case_id,kind,at);
INSERT OR IGNORE INTO schema_versions VALUES(10,unixepoch());
COMMIT;
