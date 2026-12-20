# TRIVENI AI pilot evaluation

**20 December 2026 · Team SheCodes · Local synthetic evaluation**

TRIVENI gives every reporter an individual receipt and lets a department coordinate one repair across related receipts. The application can be demonstrated to an institutional evaluator using synthetic records. Intake of real citizen information needs an approved deployment, operating team, data policy and authorized department directory. The tests below cover local software behavior.

## Demonstration

From the repository root on Windows, use the project Python environment and the built frontend.

```powershell
npm.cmd run build
.\.venv\Scripts\python.exe -m scripts.jury_showcase --workspace "$env:TEMP\triveni-pilot-showcase" --port 5188
```

Open the loopback URL printed by the launcher. It creates an isolated dataset on first use and reopens it on subsequent starts. The demo menu issues temporary sessions for the fictional citizen, central triage officer, urban water reviewer, department desks and exercise supervisor. The supervisor has state administrator privileges. A fresh workspace generates its own credentials. **Reset recording** restores the marked synthetic workspace from its baseline.

1. In one browser tab, open **My Profile**, sign out of the fixture citizen account, then register a new alias. Save the recovery code privately. Open **My Complaints** to see the empty history.
2. Choose **Report an Issue**. Enter “पानी की पाइप टूट गई है।” and select Lucknow Municipal Corporation. Review the assessment and submit. Copy the TC reference. Optional photos and recordings attached on this form are committed with the report. The selected language, original transcript when available, and reviewed text are separately inspectable.
3. In another tab, open **Demo environment → Exercise supervisor → Performance and Analytics → System health**. Refresh **Database overview** and trace the TC reference. Match the CU reference to the registrations table. No complaint text or account alias is needed for this demonstration.
4. Open the featured urban water **Staff case**, then choose the new receipt in casework. Check the suggested desk, review the classification and assign the work. Use **Messages** for a private question or department update. Open the same receipt on the citizen side. A fresh browser session can recover it by signing into the citizen account.
5. Record progress, save a fresh officer field note or photograph and submit the repair. Show the awaiting-feedback state. Confirm the repair as the citizen, or dispute it with a reason to reopen it. Refresh the administrator trace.
6. Open the seeded broken-pipeline case to demonstrate twelve receipts sharing one repair. The library fault has its own incident. Reviewers can reverse a justified link with a reason. Each receipt keeps its history. The seeded showcase also contains power, road, sanitation and police-led examples.

The cross-role browser check exercises registration, case submission, private audio, officer reply, protected PDFs and account recovery on a second browser page. The Hindi water lifecycle, shared-incident changes, resolution and reopening also have API acceptance tests. The full presentation sequence combines those checks. [Presentation guide](../JURY_DEMO.md) · [Administrator database overview screenshot](screenshots/pilot-database.png)

## Feature readiness

| Area | State | Evidence and boundary |
|---|---|---|
| Registration, profile, login and logout | Implemented locally | Pseudonymous scrypt account, expiring session, stored preferences, atomic ownership and cross-device receipt grants. Issued recovery code resets the passphrase, rotates itself and revokes account sessions. Older accounts can issue a code while signed in. |
| Citizen dashboard and history | Implemented locally | Counts use authorized receipts and work state. Blank accounts begin empty. Active views poll, refresh on focus and show storage or network errors. A separate browser walkthrough uses synthetic local state. |
| Text, location and image intake | Implemented locally | Original JPEG/PNG, compressed display copy, voice, LGD selection and consent-based location. Image-capable provider integration has a contract test. Live model observations require an authorized provider evaluation. |
| Local community verification | Verified across three browser sessions | Opt-in scoped notices, observations, private supporting photos, moderation, recognition and officer acceptance survive restart. Device push requires VAPID setup and handset acceptance. [Three-device walkthrough](THREE_DEVICE.md) |
| Voice intake and speech output | Provider/device dependent | Browser dictation or recorded/uploaded audio. Citizen can correct the transcript and choose to attach the original recording. Private playback and validation use real stored bytes. Device speech quality and live STT/TTS need testing. |
| Unified analysis | Implemented with fallback | Structured model output, grounding checks, retry, circuit breaker, review and separate original/current decisions. The measured run used deterministic multilingual rules. Independent dialect recognition and field accuracy remain unmeasured. |
| Department routing | Implemented for bundled jurisdictions | Fifteen LGD entities and fourteen internal desks. Unsupported or uncertain reports enter review. Corrections and transfers update persisted recommendations. Official assignments and SLA rules need approval. |
| Shared incidents and reversible links | Implemented locally | Asset, locality, time and evidence checks, officer decisions and immutable audit. Twelve-plus-one seed, late evidence, separation and reopening checks. Semantic reranking is optional. |
| Department workflow and lifecycle | Implemented locally | Scoped queues, assignment, progress, clarification, escalation, transfer, completion evidence, per-receipt feedback and reopening. Stale revisions are rejected. Shared closure requires affected citizens' confirmations. |
| JanVaani, notices and feedback | Implemented locally | Case-linked private and moderated threads, department updates, media, timestamps and per-reader cursors. Durable outboxes record attempts and distinguish submission, acceptance, delivery and failure. |
| WhatsApp and telephony | Implemented adapter, live acceptance pending | Signed webhook and callback tests, sender binding, consent, idempotency, media handling and status queries. Local WhatsApp configuration identifies a Sandbox. Telephone speech/keypad callbacks use the same intake. Provider-side routing is unverified. |
| Email and video rooms | Provider dependent | Protected PDF creation, SMTP outbox and signed delivery bridge. Incident rooms, invitations, participant permissions and RTC tokens. SMTP delivery, physical devices and a live two-party meeting remain unverified. |
| Maps and governance analytics | Implemented with coverage limits | Private receipt and scoped staff maps, filters, clusters, density, reference offices, straight-line distance, quarterly inspections, exports. Official resource coverage, live tile service capacity and field-verified causal findings remain open. |
| Jan Samman and performance | Implemented with synthetic policies | Reviewed contributions, eligibility and opt-in ranking. Comparable desk cohorts, date filters, workload, performance and sample thresholds use stored work and feedback. Official rewards need authorization. |
| Administration and data transparency | Implemented locally | State administrator dashboard shows accounts, distinct incidents, current membership, original complaint counts, service configuration and recent events. Redacted receipt trace links pseudonymous citizen reference, work, department, history and feedback. |
| Persistence and deployment | Implemented for one service | Ordered migrations through version 18, foreign keys, transactional writes, a persistent volume guard, readiness probe, restart recovery and SQLite backup/restore drill. Production volume, encryption, restore custody and sustained load require staging validation. |
| Android, accessibility and localization | Partial | Responsive PWA, offline shell and bilingual citizen controls. Several staff screens and error strings remain English. The supplied APK passed v2/v3 signature verification. Physical handset installation, TalkBack, microphone and GPS require device acceptance. |
| Government integration and identity assurance | External dependency | TRIVENI uses internal desk identifiers and pseudonymous accounts. Government SSO, records exchange, named responder rosters, dispatch, retention policy and official service levels require an agreement and technical onboarding. |

## Database and API

The relationships below identify the unit each feature counts. A submitted complaint is a root receipt. A report with several independent faults can have child work items. Each current work item belongs to exactly one incident. An incident can have many work items. Counters exclude withdrawn children and empty historical incidents. Resolution metrics follow the individual feedback state for the current repair cycle.

| Relationship | Persisted representation |
|---|---|
| Citizen → complaint | `citizen_accounts` and pseudonymous `citizen_identity`, linked through `citizen_wallet.case_id` to `triage_cases.id` |
| Session → private receipt access | Expiring `citizen_sessions` and per-case `wallet_grants`. Original receipts remain private bearer credentials. Signing out cascades deletion of the session's grants. |
| Complaint → source and evidence | `intake_sources`, `intake_answers`, `case_evidence`, `communication_media`. Original text, transcript and generated interpretations are separate. Older submissions may have unknown provenance. |
| Complaint → incident → desk | `triage_cases.incident_id` references `triage_incidents`. Reviewed or suggested desk ID lives in the current structured decision. `incident_work` stores work status, responsible officer, cycle and revision. The boot process reconciles configured staff roles and jurisdiction into `staff_profiles`. |
| Work → history and feedback | `triage_log`, `case_events`, `case_shared_evidence`, `case_feedback`. Audit sequence and decision payload retain prior memberships and changes. |
| Communication → delivery | Case events, communication posts, reads, relay rooms, assistance requests, notification outbox, WhatsApp inbound/jobs, pairing, consent and feedback prompts. |
| Recognition and oversight | Contribution reviews, case credits, inspections, department brief snapshots and audited routing changes. Aggregates are calculated from the eligible cohort. |

Exact columns, indexes, triggers and foreign keys are exported from a newly migrated database. The OpenAPI file lists the current operations with their request parameters and models. FastAPI's interactive reference is at `/docs` on the combined server. Some legacy response bodies are dictionaries with incomplete static response schemas. [Physical schema](database-schema.sql) · [OpenAPI contract](openapi.json) · [HTTP usage guide](PILOT_API.md) · [Architecture diagram](../ARCHITECTURE.md)

## Deployment and recovery

Use one FastAPI service and an absolute `TRIVENI_DATA_DB` file on the mounted Railway volume. The file contains original reports, private attachments and communication data. Set an explicit frontend HTTPS origin for a split deployment. Review the allowed origins, directory credentials and integrations before exposing the portal. The Docker build serves React and the API from one origin by default.

Back up the live database using SQLite online backup or the SQLite shell's `.backup`. Keep the matching application image, configuration and channel encryption secret in approved custody. Rehearse on a separate file. Startup applies additive migrations, backfills opaque references for prior accounts and leaves unknown historical registration times empty. Confirm `/api/ready`, read an existing private receipt, compare counts and check a recent audit event before switching traffic. For rollback, test the prior image on a copy first. A snapshot restore requires reconciliation of all later accepted writes. [Deployment runbook](../DEPLOYMENT.md) · [Backup and restore procedure](DEPLOYMENT.md) · [Environment settings](../.env.example)

Run the application contract export with `python -m scripts.pilot_reference`. It uses a temporary database. The capacity harness starts a new process on the original and restored databases, signs in, recovers the case, checks the assignment and private message, and verifies history and totals. The reported timings are for localhost. [Capacity results](pilot-capacity.json)

## External integration acceptance

The local environment file selects the HTTPS backend origin `https://triveni-production.up.railway.app`. WhatsApp inbound uses `/api/janvaani/twilio/inbound`. The sender includes its case-specific status callback URL when submitting outbound messages. Twilio validates using the full public URL and request parameters. The supplied configuration diagnostic reports Sandbox mode. The local check did not inspect a Twilio Console account or establish handset receipt. A tester must join the relevant Sandbox and open a messaging window. Production notifications require an approved sender, approved utility templates and verified callbacks. [Twilio signature guidance](https://www.twilio.com/docs/usage/webhooks/webhooks-security) · [Sandbox documentation](https://www.twilio.com/docs/whatsapp/sandbox) · [Channel configuration](CHANNEL_RELEASE.md)

The local environment contains an OpenAI key setting. Its validity and billed behavior were outside the offline test. Local STT/TTS keys, SMTP sandbox recipient/host, telephony webhook URL and Agora certificate were absent at inspection. A real provider acceptance run needs team-authorized credentials, destinations and any usage approval. Existing SMTP support sends authorized department briefs. Citizen email subscription and delivery remain a product gap.

## Pilot decision

The next evaluation can use the synthetic demonstration. A real-citizen pilot needs a designated service owner, a staffed desk, verified department and geographic coverage, an agreed escalation policy, approved data retention/deletion and access review, encrypted storage and backups, restored-credential custody, accessibility testing, independent security assessment and provider acceptance. Historical audit entries are append-only at the application level. Operators who control the database file remain privileged. Central and department staff credentials are administrator-provisioned. Federated staff identity, MFA and independent audit custody remain open.

For budgeting, the repository calculator assumes 1,000 complaints per month, 40 three-minute assisted sessions and USD 22 per month in fixed infrastructure. Under its illustrative token and audio prices it estimates USD 24.43 per month before staffing, messaging, taxes, redundant infrastructure and institutional support. These are planning assumptions. Obtain actual service quotes during pilot procurement. [Cost assumptions](../scripts/estimate_cost.py)

Use approved pilot traffic and response targets to decide when to move from a single volume to PostgreSQL, object storage and a separate durable worker queue. The bundled directory and local burst measurements do not establish statewide coverage or capacity. Railway documents volume mounting, backup support and replica restrictions. [Railway volume reference](https://docs.railway.com/volumes/reference)

The release evidence records the exact checks, results and limitations. [Acceptance report](PILOT_TESTS.md)
