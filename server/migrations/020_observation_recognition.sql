BEGIN IMMEDIATE;
CREATE TABLE observation_awards(
 contribution INTEGER NOT NULL REFERENCES local_contributions(id), revision INTEGER NOT NULL,
 incident_id TEXT NOT NULL REFERENCES triage_incidents(id), event INTEGER NOT NULL UNIQUE REFERENCES triage_log(seq),
 PRIMARY KEY(contribution,revision));
INSERT INTO schema_versions VALUES(20,unixepoch());
COMMIT;
