BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS wa_intake_consent(handle TEXT PRIMARY KEY REFERENCES wa_subscriptions(handle));
CREATE TABLE IF NOT EXISTS wa_opt_out(handle TEXT PRIMARY KEY REFERENCES wa_subscriptions(handle),received REAL NOT NULL);
CREATE TABLE IF NOT EXISTS wa_feedback_prompts(
 job_id INTEGER PRIMARY KEY REFERENCES wa_jobs(id), incident_id TEXT NOT NULL, cycle INTEGER NOT NULL,
 answer TEXT CHECK(answer IN ('confirmed','disputed')));
-- Prior versions used the resolution audit sequence as the feedback outbox key.
INSERT OR IGNORE INTO wa_feedback_prompts(job_id,incident_id,cycle)
 SELECT j.id,e.incident_id,e.cycle FROM wa_jobs j
 JOIN triage_log l ON l.case_id=j.case_id AND l.action='resolution_submitted'
     AND (j.dedup=CAST(l.seq AS TEXT)||'/feedback' OR j.dedup=CAST(l.seq AS TEXT)||'/feedback/'||j.handle)
 JOIN json_each(l.payload,'$.evidence_refs') ref JOIN case_evidence e ON e.id=ref.value
 WHERE j.event='feedback_requested' AND e.incident_id IS NOT NULL AND e.cycle IS NOT NULL;
CREATE INDEX IF NOT EXISTS wa_jobs_case_history ON wa_jobs(case_id,id);
INSERT OR IGNORE INTO schema_versions VALUES(15,unixepoch());
COMMIT;
