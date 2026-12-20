# Local acceptance report

**20 December 2026 · Windows · Python 3.13 · built React application · Edge/Playwright**

The API and browser checks used disposable SQLite files, synthetic reports and temporary credentials. The restoration drill launched separate server processes. Provider tests used controlled responses and signed callbacks. The tests made no paid inference requests and sent no outbound messages to a person or department.

## Acceptance scenarios

| Scenario | Result | What was exercised |
|---|---|---|
| A. Registration | Pass locally | Register, profile preferences, private wallet, log out, sign in on a fresh browser page, recover with an offline code. Old sessions and a used code are rejected. Administrator sees a pseudonymous registration. |
| B. Complete lifecycle | Pass locally | Signed-in Hindi water complaint, urban water queue, assignment, progress, field evidence, resolution submission and citizen confirmation. The redacted database view reflects the same receipt and disposition. |
| C. Related incidents | Pass locally | Twelve separate receipts in one reviewed pipeline incident, separate library fault, explicit unlink with audit, different LGD area, different asset/category and expired 72-hour candidate window. |
| D. Department operations | Pass locally | Five showcase receipts opened as citizen and assigned staff. Water, power, roads, sanitation and police casework and scoped PDFs verified. The central officer, department reviewer and water desk received 403 on the database overview. The state administrator received 200. |
| E. Ambiguous report | Pass on synthetic fixtures | Rules fallback, clarification, abstention, schema validation, missing location, contradictory indicators and unsupported department outputs. Field accuracy remains unmeasured. |
| F. Communication | Pass locally | Citizen saves private audio, authorized staff plays it and posts an update, citizen reloads the correct thread. Case history and the original attached recording remain available after reauthentication. |
| G. External delivery | Adapter pass; live acceptance outstanding | Twilio signature, MessageSid replay, private pairing, opt-out, message-window rules, approved template checks and authenticated callbacks. SMTP retries, PDF attachment, delivery confirmation and failure handling exercised on isolated transports. No handset or mailbox receipt observed. |
| H. Reopened grievance | Pass locally | Citizen disputes a repair and supplies a reason. Reopened department work, audit entry, individual feedback and administrator trace agree. |
| I. Maps and recognition | Pass locally | Private reported coordinates, date/filter scope, matching reference office and separate map layers. Reviewed evidence and eligible feedback determine recognition. Rankings use thresholded cohorts. |
| J. Recovery and access | Pass locally | Account, case, assignment, private message and audit survive a server restart and an independent restored backup. Tests also cover invalid ownership, rollback on failed admission, interrupted triage, stale revisions and provider failure. |

## Commands and evidence

| Check | Result |
|---|---|
| `python -m unittest discover -s tests -q` | 67 tests passed. API, DB, lifecycle, negative authorization, AI schema, channel adapters, migrations and release startup. The suite includes the additional pilot acceptance tests. |
| `npm.cmd run build` | TypeScript and Vite production build succeeded. The lazy video SDK chunk is approximately 1.57 MB before gzip. Vite emits a chunk size warning. |
| `npm.cmd run lint` | No errors. The repository reports 67 React warnings, including rendering purity and effect dependencies. |
| `python -m server.datasets --check` | Validated 15 LGD entities, 14 example desks, 150 demo reports and 30 held-out reports. |
| `python -m scripts.evaluate_api --output docs/pilot-api-evaluation.json` | Fallback classified 30/30 regression and 20/20 blind synthetic cases correctly and flagged all 15 fixture emergencies. It issued 43 correct routing candidates and abstained on seven. All 50 were queued for human review. Language labels matched 40/50. [Results](pilot-api-evaluation.json) |
| `npm.cmd run evaluate:data` | The separate legacy browser walkthrough classified 12/30, missed six of seven fixture emergencies and proposed zero of three matching pairs. Keep that walkthrough explicitly fictional. Operational intake uses FastAPI. |
| `python -m scripts.check_capacity --output docs/pilot-capacity.json` | Four loopback bursts of 10, 25, 50 and 100 mixed requests, 185 successful responses, 38 stored complaints, verified restart and restore. The JSON gives per-endpoint p50/p95, memory and query plan. These are short bursts against a small synthetic DB. [Measurements](pilot-capacity.json) |
| `python -m scripts.pilot_reference` | Generated a schema-only database reference and 125 operations across 113 OpenAPI paths. Operation IDs checked for uniqueness. |
| `python -m scripts.check_release` | Checked tracked private-file exclusions and the built public assets for configured secret values. Independent security certification remains outside this check. |

Run the following from the repository root with `TRIVENI_TEST_BROWSER=msedge` on Windows. The first six scripts start their own isolated service.

| Browser check | Observed result |
|---|---|
| `tests/e2e_pilot.py` | Mobile-width Hindi submission, selected image preview, original WAV attachment and private playback, sign-out, recovery code and restored receipt. |
| `tests/e2e_consolidation.py` | Cross-role messages and files, profile persistence, account recovery on a separate browser page without manual linking, administrator receipt trace and PDF downloads. |
| `tests/e2e_operations.py` | Mobile intake, evidence, receipt export, desk assignment, repair, feedback, recognition and audit. |
| `tests/e2e_wa_updates.py` | Browser consent, receipt binding, delivery indicators and persisted opt-out against the test adapter. |
| `tests/e2e_responsive.py` | Seven widths from 320 to 1440 pixels, public/staff routes, role gate, language control, offline draft and static-cache isolation. |
| `tests/e2e_device.py` | Installability, keyboard entry, throttled networking, simulated dictation and GPS, failed request and same-key retry. |
| `tests/check_hosted_jury.py --browser` | Local hosted-mode presenter gate, separate databases, scoped desks, protected PDFs, restart and wallet isolation. |
| `tests/check_showcase_channels.py --port PORT --browser` | Five populated case journeys, both role dashboards and rankings. The first direct loopback run exposed an origin mismatch when the OS chose the port. The launcher now checks the bound port. The rerun passed, and a foreign Origin was rejected. |

The supplied APK is package `app.shecodes.triveni`, version 1.0, minimum SDK 24 and target SDK 35. Android build-tools 35.0.1 verified its v2 and v3 signatures. Its executable contains the deployed HTTPS origin. ADB reported zero connected targets. Installation, actual camera/microphone/GPS, TalkBack, release-key custody and live calls remain unverified. No Gradle build project was found in the workspace or submission archive. The APK and archive supplied with the project were not rebuilt.

## Material changes

| Change | Reason and behavior |
|---|---|
| Migrations 016–018 | Persist pseudonymous account references and recovery digests, expiring session grants, intake provenance, original media associations and a credential-free staff directory. Older accounts receive opaque references without invented registration dates. |
| Canonical intake | A signed-in receipt, account link, source, selected evidence and safety screen commit before processing. Media replay validates a payload fingerprint. Signed WhatsApp and telephone adapters record their actual channel. |
| Recovery and synchronization | Startup and periodic scans reclaim abandoned analysis leases. Signed-in wallets synchronize from storage. Review queue polling preserves the revision that an officer actually opened. The UI distinguishes an expired session from anonymous submission. |
| Administrator overview | Fixed, read-only queries expose counts and bounded relationship history. The administrator can prove an account/receipt association without exposing raw tokens, report contents or unrestricted queries. |
| Demonstration and deployment | Added scoped reviewer and central officer shortcuts to the isolated launcher. Existing baselines migrate after reset. The Railway readiness probe checks storage and migration status. The single-volume SQLite design preserves existing data and deployment compatibility. |

Remaining institutional and integration dependencies are listed in the [pilot decision](PILOT.md).
