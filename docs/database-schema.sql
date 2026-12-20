-- Reference DDL. Run application migrations to initialize a database.
CREATE TABLE assistance(
 id TEXT PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES triage_incidents(id), case_id TEXT NOT NULL REFERENCES triage_cases(id),
 department TEXT NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL,
 UNIQUE(incident_id,department));

CREATE TABLE case_credits(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), kind TEXT NOT NULL, points INTEGER NOT NULL,
 at REAL NOT NULL, PRIMARY KEY(case_id,kind));

CREATE TABLE case_events(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL,
 actor TEXT NOT NULL, kind TEXT NOT NULL, note TEXT NOT NULL, original_language TEXT,
 translation TEXT, translation_language TEXT);

CREATE TABLE case_evidence(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL,
 actor TEXT NOT NULL, caption TEXT NOT NULL, jpeg BLOB,
 incident_id TEXT REFERENCES triage_incidents(id), cycle INTEGER);

CREATE TABLE case_feedback(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id),
 incident_id TEXT NOT NULL REFERENCES triage_incidents(id), cycle INTEGER NOT NULL, at REAL NOT NULL,
 outcome TEXT NOT NULL, rating INTEGER NOT NULL, note TEXT NOT NULL, UNIQUE(case_id,incident_id,cycle));

CREATE TABLE case_recognition(
 case_id TEXT PRIMARY KEY REFERENCES triage_cases(id), evidence_id TEXT NOT NULL REFERENCES case_evidence(id),
 approved REAL NOT NULL, points INTEGER NOT NULL, public INTEGER NOT NULL DEFAULT 0);

CREATE TABLE case_shared_evidence(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), evidence_id TEXT NOT NULL REFERENCES case_evidence(id),
 PRIMARY KEY(case_id,evidence_id));

CREATE TABLE channel_context(
 handle TEXT PRIMARY KEY REFERENCES channel_sessions(handle), location TEXT NOT NULL DEFAULT '',
 pending_photo BLOB, caption TEXT NOT NULL DEFAULT '', media_id TEXT NOT NULL DEFAULT '');

CREATE TABLE channel_events(
 handle TEXT NOT NULL REFERENCES channel_sessions(handle), event_id TEXT NOT NULL, reply TEXT NOT NULL,
 PRIMARY KEY(handle,event_id));

CREATE TABLE channel_sessions(
 handle TEXT PRIMARY KEY, channel TEXT NOT NULL, state TEXT NOT NULL, draft TEXT NOT NULL DEFAULT '',
 case_id TEXT REFERENCES triage_cases(id), updated REAL NOT NULL);

CREATE TABLE child_tickets(
 child TEXT PRIMARY KEY REFERENCES triage_cases(id), parent TEXT NOT NULL REFERENCES triage_cases(id),
 ordinal INTEGER NOT NULL, UNIQUE(parent,ordinal), CHECK(child<>parent));

CREATE TABLE citizen_accounts(alias TEXT PRIMARY KEY,salt BLOB NOT NULL,verification BLOB NOT NULL);

CREATE TABLE citizen_avatars (
 alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias), image BLOB NOT NULL
);

CREATE TABLE citizen_identity (
    alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias),
    reference TEXT NOT NULL UNIQUE,
    registered_at REAL,
    recovery_hash TEXT
);

CREATE TABLE citizen_preferences (
 alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias),
 preferences TEXT NOT NULL
);

CREATE TABLE citizen_sessions(hash TEXT PRIMARY KEY,alias TEXT NOT NULL REFERENCES citizen_accounts(alias),expires REAL NOT NULL);

CREATE TABLE citizen_wallet(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),alias TEXT NOT NULL REFERENCES citizen_accounts(alias),recovery_hash TEXT);

CREATE TABLE communication_media (
 event_id INTEGER PRIMARY KEY REFERENCES case_events(id),
 mime TEXT NOT NULL, content BLOB NOT NULL
);

CREATE TABLE communication_posts(
 event_id INTEGER PRIMARY KEY REFERENCES case_events(id), incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 channel TEXT NOT NULL CHECK(channel IN ('official','community','private')), state TEXT NOT NULL,
 published_text TEXT, author_desk TEXT, reviewed_by TEXT);

CREATE TABLE communication_reads(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), reader TEXT NOT NULL, channel TEXT NOT NULL,
 through_event INTEGER NOT NULL, PRIMARY KEY(case_id,reader,channel));

CREATE TABLE contribution_reviews(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 cycle INTEGER NOT NULL, revision INTEGER NOT NULL, reviewed REAL NOT NULL, actor TEXT NOT NULL,
 usefulness INTEGER NOT NULL, accuracy INTEGER NOT NULL, assistance INTEGER NOT NULL, participation INTEGER NOT NULL,
 reason TEXT NOT NULL, PRIMARY KEY(case_id,incident_id,cycle)
);

CREATE TABLE demo_showcase(slug TEXT PRIMARY KEY,title TEXT NOT NULL,case_id TEXT NOT NULL UNIQUE REFERENCES triage_cases(id));

CREATE TABLE feedback_reviews(
 case_id TEXT NOT NULL REFERENCES triage_cases(id), incident_id TEXT NOT NULL, cycle INTEGER NOT NULL,
 outcome TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', reviewed_by TEXT, example TEXT,
 PRIMARY KEY(case_id,incident_id,cycle));

CREATE TABLE fixture_candidate (report_id TEXT REFERENCES fixture_report,
        department_id TEXT REFERENCES fixture_department, PRIMARY KEY(report_id,department_id));

CREATE TABLE fixture_department (id TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE fixture_incident (split TEXT, id TEXT, PRIMARY KEY(split,id));

CREATE TABLE fixture_location (id TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE fixture_metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE fixture_report (
        id TEXT PRIMARY KEY, split TEXT NOT NULL CHECK(split IN ('demo','evaluation')),
        location_id TEXT REFERENCES fixture_location, incident_id TEXT, value TEXT NOT NULL,
        FOREIGN KEY(split,incident_id) REFERENCES fixture_incident(split,id));

CREATE TABLE image_fingerprints(
 evidence_id TEXT PRIMARY KEY REFERENCES case_evidence(id), case_id TEXT NOT NULL REFERENCES triage_cases(id),
 digest TEXT NOT NULL);

CREATE TABLE incident_briefs(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), version INTEGER NOT NULL,
 fingerprint TEXT NOT NULL, created REAL NOT NULL, snapshot TEXT NOT NULL, pdf BLOB,
 UNIQUE(case_id,version));

CREATE TABLE incident_work(
 incident_id TEXT PRIMARY KEY REFERENCES triage_incidents(id),
 status TEXT NOT NULL DEFAULT 'new', assignee TEXT, first_review REAL,
 cycle INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 0);

CREATE TABLE inspections(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), quarter TEXT NOT NULL, department TEXT NOT NULL,
 state TEXT NOT NULL, reason TEXT NOT NULL, findings TEXT, follow_up TEXT, created REAL NOT NULL, revision INTEGER NOT NULL DEFAULT 0);

CREATE TABLE intake_answers(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),answers TEXT NOT NULL);

CREATE TABLE intake_photos(
 case_id TEXT PRIMARY KEY REFERENCES triage_cases(id), evidence_id TEXT NOT NULL UNIQUE REFERENCES case_evidence(id),
 mime TEXT NOT NULL, original BLOB NOT NULL, digest TEXT NOT NULL);

CREATE TABLE intake_previews(
 id TEXT PRIMARY KEY, owner_hash TEXT NOT NULL, payload TEXT NOT NULL,
 expires REAL NOT NULL, lease_until REAL NOT NULL, result TEXT
);

CREATE TABLE intake_sources(
    case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),
    channel TEXT NOT NULL CHECK(channel IN ('web','whatsapp','telephone','api')),
    method TEXT NOT NULL CHECK(method IN ('text','dictation','recording','channel')),
    preferred_language TEXT,
    location_source TEXT NOT NULL,
    original_transcript TEXT,
    audio_event INTEGER UNIQUE REFERENCES communication_media(event_id),
    fingerprint TEXT NOT NULL
);

CREATE TABLE local_contributions(
 id INTEGER PRIMARY KEY, issue TEXT NOT NULL REFERENCES local_issues(id),
 alias TEXT NOT NULL REFERENCES citizen_accounts(alias), kind TEXT NOT NULL CHECK(kind IN ('observed','information','dispute','unsure')),
 comment TEXT NOT NULL, photo BLOB, state TEXT NOT NULL CHECK(state IN ('pending','reviewed','flagged','withdrawn')),
 updated REAL NOT NULL, created REAL NOT NULL, revision INTEGER NOT NULL, UNIQUE(issue,alias));

CREATE TABLE local_issues(
 case_id TEXT PRIMARY KEY REFERENCES triage_cases(id), id TEXT NOT NULL UNIQUE,
 locality TEXT, category TEXT, visible INTEGER NOT NULL DEFAULT 0,
 photo_approved INTEGER NOT NULL DEFAULT 0, held INTEGER NOT NULL DEFAULT 0);

CREATE TABLE local_notices(
 id INTEGER PRIMARY KEY, alias TEXT NOT NULL REFERENCES citizen_accounts(alias),
 issue TEXT NOT NULL REFERENCES local_issues(id), locality TEXT NOT NULL, action TEXT NOT NULL,
 event INTEGER NOT NULL REFERENCES triage_log(seq), created REAL NOT NULL, seen INTEGER NOT NULL DEFAULT 0,
 UNIQUE(alias,issue,event));

CREATE TABLE local_preferences(
 alias TEXT PRIMARY KEY REFERENCES citizen_accounts(alias), locality TEXT NOT NULL,
 enabled INTEGER NOT NULL CHECK(enabled IN (0,1)));

CREATE TABLE local_push_devices(
 endpoint TEXT PRIMARY KEY, session TEXT NOT NULL REFERENCES citizen_sessions(hash) ON DELETE CASCADE, keys_json TEXT NOT NULL);

CREATE TABLE local_push_jobs(
 notice INTEGER NOT NULL REFERENCES local_notices(id), endpoint TEXT NOT NULL REFERENCES local_push_devices(endpoint) ON DELETE CASCADE,
 state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0, PRIMARY KEY(notice,endpoint));

CREATE TABLE message_receipts (
 case_id TEXT NOT NULL, actor TEXT NOT NULL, request_id TEXT NOT NULL,
 fingerprint TEXT NOT NULL, event_id INTEGER NOT NULL REFERENCES case_events(id),
 PRIMARY KEY(case_id,actor,request_id)
);

CREATE TABLE notice_briefs(notice_id INTEGER PRIMARY KEY REFERENCES notification_outbox(id),brief_id INTEGER NOT NULL REFERENCES incident_briefs(id));

CREATE TABLE notice_cursors(actor TEXT NOT NULL,case_id TEXT NOT NULL,last_seq INTEGER NOT NULL,
 PRIMARY KEY(actor,case_id));

CREATE TABLE notification_outbox(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), department TEXT,
 event TEXT NOT NULL, dedup TEXT NOT NULL UNIQUE, created REAL NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
 attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0, ack REAL, lease TEXT);

CREATE TABLE observation_awards(
 contribution INTEGER NOT NULL REFERENCES local_contributions(id), revision INTEGER NOT NULL,
 incident_id TEXT NOT NULL REFERENCES triage_incidents(id), event INTEGER NOT NULL UNIQUE REFERENCES triage_log(seq),
 PRIMARY KEY(contribution,revision));

CREATE TABLE photo_assessments(
 case_id TEXT PRIMARY KEY REFERENCES intake_photos(case_id), state TEXT NOT NULL, model TEXT, observations TEXT NOT NULL);

CREATE TABLE receipt_push_devices(
 endpoint TEXT PRIMARY KEY REFERENCES local_push_devices(endpoint) ON DELETE CASCADE);

CREATE TABLE receipt_push_jobs(
 event INTEGER NOT NULL REFERENCES triage_log(seq),
 alias TEXT NOT NULL REFERENCES citizen_accounts(alias),
 endpoint TEXT NOT NULL REFERENCES receipt_push_devices(endpoint) ON DELETE CASCADE,
 state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0,
 PRIMARY KEY(event,endpoint));

CREATE TABLE relay_agents(room TEXT NOT NULL REFERENCES relay_rooms(id),uid INTEGER NOT NULL,
 request_key TEXT NOT NULL,session TEXT,state TEXT NOT NULL,expires REAL NOT NULL,PRIMARY KEY(room,uid));

CREATE TABLE relay_facts(
 id INTEGER PRIMARY KEY, room TEXT NOT NULL REFERENCES relay_rooms(id), at REAL NOT NULL,
 actor TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL, reason TEXT NOT NULL);

CREATE TABLE relay_members(
 room TEXT NOT NULL REFERENCES relay_rooms(id), uid INTEGER NOT NULL, actor TEXT NOT NULL,
 token_hash TEXT NOT NULL, expires REAL NOT NULL, PRIMARY KEY(room,actor), UNIQUE(room,uid));

CREATE TABLE relay_rooms(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 opened REAL NOT NULL, ended REAL);

CREATE TABLE required_assistance(request_id TEXT PRIMARY KEY REFERENCES assistance(id),due REAL,state TEXT NOT NULL DEFAULT 'open');

CREATE TABLE responder_positions(actor TEXT PRIMARY KEY,incident_id TEXT NOT NULL REFERENCES triage_incidents(id),
 lat REAL NOT NULL,lon REAL NOT NULL,accuracy_m REAL NOT NULL,expires REAL NOT NULL);

CREATE TABLE responder_updates(
 id INTEGER PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES triage_incidents(id), department TEXT NOT NULL,
 state TEXT NOT NULL, event_id INTEGER NOT NULL REFERENCES case_events(id));

CREATE TABLE routing_changes(
 version INTEGER PRIMARY KEY, example_seq INTEGER NOT NULL UNIQUE REFERENCES triage_examples(decision_seq),
 status TEXT NOT NULL, proposed_by TEXT NOT NULL, approved_by TEXT, created REAL NOT NULL);

CREATE TABLE schema_versions(version INTEGER PRIMARY KEY, applied REAL NOT NULL);

CREATE TABLE staff_profiles(
    actor TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    department TEXT,
    location_ids TEXT CHECK(location_ids IS NULL OR json_valid(location_ids)),
    enabled INTEGER NOT NULL CHECK(enabled IN (0,1))
);

CREATE TABLE staff_sessions(
 hash TEXT PRIMARY KEY, actor TEXT NOT NULL, credential_digest TEXT NOT NULL, expires REAL NOT NULL);

CREATE TABLE summary_notices(notice_id INTEGER PRIMARY KEY REFERENCES notification_outbox(id),snapshot TEXT NOT NULL);

CREATE TABLE technical_reports (
 id TEXT PRIMARY KEY, created REAL NOT NULL, component TEXT NOT NULL, description TEXT NOT NULL
);

CREATE TABLE triage_cases(
 id TEXT PRIMARY KEY, receipt TEXT NOT NULL UNIQUE, owner_hash TEXT NOT NULL, text TEXT NOT NULL,
 location_id TEXT, location_label TEXT NOT NULL, received REAL NOT NULL, stage TEXT NOT NULL,
 safety TEXT NOT NULL, incident_id TEXT NOT NULL REFERENCES triage_incidents(id), original TEXT, current TEXT,
 run_info TEXT, candidates TEXT NOT NULL DEFAULT '[]', revision INTEGER NOT NULL DEFAULT 0,
 lease TEXT, lease_until REAL, reviewed INTEGER NOT NULL DEFAULT 0);

CREATE TABLE triage_examples(
 decision_seq INTEGER PRIMARY KEY REFERENCES triage_log(seq), approved_at REAL NOT NULL, value TEXT NOT NULL);

CREATE TABLE triage_incidents(id TEXT PRIMARY KEY);

CREATE TABLE triage_log(
 seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL,
 actor TEXT NOT NULL, action TEXT NOT NULL, payload TEXT NOT NULL);

CREATE TABLE verification_reviews(
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES triage_cases(id), at REAL NOT NULL, actor TEXT NOT NULL,
 state TEXT NOT NULL, reason TEXT NOT NULL);

CREATE TABLE wa_case_links(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),handle TEXT NOT NULL REFERENCES wa_subscriptions(handle),enabled INTEGER NOT NULL DEFAULT 1);

CREATE TABLE wa_case_sources(case_id TEXT PRIMARY KEY REFERENCES triage_cases(id),original TEXT NOT NULL,web_hash TEXT);

CREATE TABLE wa_feedback_prompts(
 job_id INTEGER PRIMARY KEY REFERENCES wa_jobs(id), incident_id TEXT NOT NULL, cycle INTEGER NOT NULL,
 answer TEXT CHECK(answer IN ('confirmed','disputed')));

CREATE TABLE wa_inbound(sid TEXT PRIMARY KEY,handle TEXT NOT NULL,received REAL NOT NULL,
 payload TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'queued',attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0);

CREATE TABLE wa_intake_consent(handle TEXT PRIMARY KEY REFERENCES wa_subscriptions(handle));

CREATE TABLE wa_jobs(id INTEGER PRIMARY KEY,handle TEXT NOT NULL,case_id TEXT NOT NULL,
 event TEXT NOT NULL,dedup TEXT UNIQUE NOT NULL,created REAL NOT NULL,state TEXT NOT NULL DEFAULT 'queued',
 attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0,sid TEXT UNIQUE,lease TEXT,reply_cipher BLOB);

CREATE TABLE wa_opt_out(handle TEXT PRIMARY KEY REFERENCES wa_subscriptions(handle),received REAL NOT NULL);

CREATE TABLE wa_pairing(code_hash TEXT PRIMARY KEY,case_id TEXT NOT NULL REFERENCES triage_cases(id),purpose TEXT NOT NULL,handle TEXT,expires REAL NOT NULL);

CREATE TABLE wa_questions(handle TEXT PRIMARY KEY REFERENCES wa_subscriptions(handle),question TEXT,answers TEXT NOT NULL DEFAULT '[]',original TEXT NOT NULL DEFAULT '',answer_sid TEXT,reply_sid TEXT,reply TEXT);

CREATE TABLE wa_subscriptions(handle TEXT PRIMARY KEY,address_cipher BLOB NOT NULL,
 opted_in INTEGER NOT NULL DEFAULT 0,last_inbound REAL NOT NULL,language TEXT NOT NULL DEFAULT 'en');

CREATE TABLE wallet_grants (
    session_hash TEXT NOT NULL REFERENCES citizen_sessions(hash) ON DELETE CASCADE,
    case_id TEXT NOT NULL REFERENCES citizen_wallet(case_id),
    token_hash TEXT NOT NULL UNIQUE,
    PRIMARY KEY(session_hash,case_id)
);

CREATE TABLE withdrawn_tickets(
 child TEXT PRIMARY KEY REFERENCES child_tickets(child), reason TEXT NOT NULL);

CREATE INDEX assistance_desk ON assistance(department,state);

CREATE INDEX case_events_owner ON case_events(case_id,id);

CREATE INDEX case_events_summary ON case_events(case_id,kind,at);

CREATE INDEX citizen_session_expiry ON citizen_sessions(expires);

CREATE INDEX communication_thread ON communication_posts(incident_id,channel,event_id);

CREATE INDEX evidence_incident_cycle ON case_evidence(incident_id,cycle);

CREATE INDEX evidence_owner ON case_evidence(case_id);

CREATE INDEX feedback_incident_cycle ON case_feedback(incident_id,cycle);

CREATE INDEX local_activity_by_author ON local_contributions(alias,updated);

CREATE INDEX local_inbox ON local_notices(alias,id);

CREATE INDEX local_push_pending ON local_push_jobs(state,next_at);

CREATE INDEX local_subscribers ON local_preferences(locality,enabled);

CREATE INDEX matching_image_digest ON image_fingerprints(digest);

CREATE INDEX notification_pending ON notification_outbox(state,next_at);

CREATE INDEX pending_analysis ON triage_cases(stage,lease_until,received)
    WHERE stage IN ('received','processing');

CREATE INDEX preview_expiry ON intake_previews(expires);

CREATE INDEX receipt_push_pending ON receipt_push_jobs(state,next_at);

CREATE UNIQUE INDEX relay_one_open ON relay_rooms(case_id) WHERE ended IS NULL;

CREATE INDEX responder_state ON responder_updates(incident_id,department,id);

CREATE INDEX triage_incident_members ON triage_cases(incident_id,received);

CREATE INDEX triage_location_time ON triage_cases(location_id,received);

CREATE INDEX triage_log_by_case ON triage_log(case_id,seq);

CREATE INDEX verification_case ON verification_reviews(case_id,id);

CREATE INDEX wa_jobs_case_history ON wa_jobs(case_id,id);

CREATE INDEX wa_jobs_ready ON wa_jobs(state,next_at);

CREATE INDEX wa_pairing_expiry ON wa_pairing(expires);

CREATE INDEX wallet_by_account ON citizen_wallet(alias,case_id);

CREATE VIEW active_child_tickets AS SELECT * FROM child_tickets
 WHERE child NOT IN (SELECT child FROM withdrawn_tickets);

CREATE VIEW eligible_case_recognition AS
 SELECT r.* FROM case_recognition r JOIN triage_cases c ON c.id=r.case_id
 JOIN incident_work w ON w.incident_id=c.incident_id
 WHERE w.status='verified' AND c.id NOT IN (SELECT child FROM withdrawn_tickets)
 AND coalesce((SELECT v.state FROM verification_reviews v WHERE v.case_id=c.id AND v.state IN ('genuine','confirmed_bogus') ORDER BY id DESC LIMIT 1),'genuine')='genuine';

CREATE TRIGGER citizen_registration AFTER INSERT ON citizen_accounts
BEGIN
    INSERT INTO citizen_identity(alias,reference,registered_at)
    VALUES(NEW.alias,'CU-' || lower(hex(randomblob(12))),unixepoch());
END;

CREATE TRIGGER triage_log_immutable_delete BEFORE DELETE ON triage_log
 BEGIN SELECT RAISE(ABORT,'immutable audit'); END;

CREATE TRIGGER triage_log_immutable_update BEFORE UPDATE ON triage_log
 BEGIN SELECT RAISE(ABORT,'immutable audit'); END;
