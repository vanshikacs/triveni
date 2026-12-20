# Three-device community verification demonstration

For the signed v1.1 APK, current staging status, presenter workspace and device acceptance sheet, see the [UP RISE release](UP_RISE.md). This document records the earlier local workflow.

A reporter, a neighbor and a roads officer follow one new road complaint from intake to acceptance. Each participant signs into a separate account. The reporter retains a private TC receipt. The neighbor receives a separate LI reference that opens only the locality-level issue. The officer can inspect both sources of evidence on the TC record.

## Launch and access

Use the production frontend build and an isolated synthetic database. The launcher creates two subscribed citizens and a roads officer scoped to Lucknow Municipal Corporation. It also provisions a separate state administrator for the database demonstration. All four credentials are randomly generated once per workspace.

```powershell
npm.cmd ci
npm.cmd run build
.\.venv\Scripts\python.exe -m pip install -r server/requirements.txt
$demoDir = Join-Path $env:TEMP 'triveni-three-device-demo'
.\.venv\Scripts\python.exe -m scripts.community_demo --workspace $demoDir --port 5190
```

Open **http://127.0.0.1:5190** for a one-computer rehearsal. The launcher prints the location of **presenter-accounts.json**. Open that file privately on the presenter’s computer. Its keys are the two citizen aliases and the two staff credential labels. Each device needs only its own password or staff credential.

For physical devices, all three browsers need the same reachable HTTPS origin. On an authorized demo network, stop the loopback launcher, then start it with the certificate for the demo hostname and its private key. Replace the example paths and bind address with the demo server's settings.

```powershell
.\.venv\Scripts\python.exe -m scripts.community_demo --workspace $demoDir --host 0.0.0.0 --port 5190 --tls-cert C:\demo-tls\fullchain.pem --tls-key C:\demo-tls\private-key.pem
```

Open **https://YOUR-DEMO-HOST:5190** on both phones and the laptop. Each device must trust the certificate, resolve the hostname and be able to reach the port. An institutional TLS reverse proxy can instead forward the same approved origin to the loopback listener. The provided Android APK has a fixed deployed origin. Mobile web is the tested route for selecting a separate staging origin. The standalone launcher deliberately strips provider credentials and uses the text rules fallback. Use the normal application service in an approved staging environment for provider acceptance.

Run the preflight in a second terminal with the same workspace and origin.

```powershell
.\.venv\Scripts\python.exe -m scripts.community_preflight --workspace $demoDir --origin http://127.0.0.1:5190
```

Preflight signs in the three participants, checks their locality or department, obtains authorized foreground cursors, checks storage readiness and reads redacted integration configuration. It closes its own sessions. Phone 2 shows its browser's actual permission state under **Local civic activity → Check device delivery**.

## Presentation sequence

1. **Phone 2** opens **My Profile**, signs in as **citizen_b**, then opens **Local civic activity** from Home. Confirm the subscribed locality is **Lucknow**. Keep the inbox open.
2. **Laptop** opens **/#desk**, signs in with the **roads_officer** credential and opens the notification bell. The officer can also watch the queue directly.
3. **Phone 1** signs in as **citizen_a** under **My Profile**, then opens **/#report/photo**. Take or choose a JPEG or PNG. Select **Lucknow · municipal_corporation** in the LGD selector. For the offline rules demonstration, describe a visible fault, for example “There is a large pothole in the road near the public bus stop.” A photo-only report can go to central review when classification is uncertain.
4. Select **Invite local observations about this public infrastructure issue**, then **Submit photo report now**. The form shows upload progress. The receipt becomes available after the transaction commits. Photo intake accepts one JPEG or PNG up to 12 MiB and 32 megapixels. The server retains the original uploaded bytes privately and generates a metadata-stripped, compressed JPEG for display and optional model input.
5. **Phone 2** opens **Road condition · Help verify** from the inbox, or the corresponding alert from the bell. Choose an observation, add a comment and optionally a JPEG or PNG up to 2 MiB. **Save observation** creates one contribution. Editing or withdrawing it updates that record. Comments and supporting photos are visible to authorized officers and the contributor.
6. **Laptop** opens **department recommended** in the bell. Inspect the original report, evidence, assessment, jurisdiction, proposed incident links, status and community observation. Open **View contributed photograph**. Use **Review routing and incident links** for a documented correction. Choose **Incident action → Accept**, enter an action note and save. No community response is required for this action.
7. **Phone 1** opens the private receipt under **My Complaints** and the bell. Both show the acceptance. **Phone 2** sees **Accepted for processing** on the issue. A clarification can be answered in the private complaint conversation. The normal department workflow supports progress, repair evidence, submission for feedback, confirmation and reopening.
8. **Administrator**, in a fourth session if desired, opens **Performance and Analytics → System health → Database overview** and traces the TC reference. The trace shows the pseudonymous reporter, original file metadata, visual assessment state, LI relationship, contributor reference, recipient notices, department, work status and audit entries.

To repeat, stop the synthetic server and append **--reset** to its launch command. This restores only the named, marked workspace from its baseline. A second launcher cannot acquire the running workspace lock. Reset invalidates exercise sessions. Sign in again. Starting without the reset flag preserves the reports.

## Data and delivery

```mermaid
flowchart LR
  A[Phone 1 · reporter] -->|Authenticated intake plus photo| C[(SQLite · complaint, original, wallet, audit)]
  C --> T[Safety screening and leased analysis]
  T --> D[Jurisdiction-scoped department queue]
  T --> P[Consent, infrastructure category, safety and locality checks]
  P --> N[(Local issue and recipient notices)]
  N -->|Authorized foreground update| B[Phone 2 · neighbor]
  N -->|Optional Web Push job| W[Browser service worker]
  B -->|Observation and private evidence| E[(One contribution per neighbor and issue)]
  E --> D
  D -->|Officer decision and timeline| C
  C -->|Private status| A
  C -->|Eligible local status| N
```

The audit log, department outbox and local notices are committed with their source changes. A foreground client calls **GET /api/live/citizen** or **/api/live/staff** with its bearer header and previous cursor. The server checks the session and current audience while waiting, returning an opaque invalidation cursor. The browser refetches the authorized screen. Long polling works through the existing HTTP proxy and avoids placing bearer tokens in URLs. Focus, reconnect, periodic refresh and the eight-second degraded retry path recover current state. The inbox remains readable after a restart. Notifications have unique event-recipient constraints and persistent read states. Pages of notification history use a stable ID cursor.

| Transition | Durable evidence |
|---|---|
| Report received and analysis started | TC record, wallet, original file, evidence row, `received`, `safety_screened`, `analysis_started` |
| Analysis completed or human review required | Original and effective decision, model/run information, photo assessment, `analysis_completed` or `analysis_failed` and `fallback_queued`, review stage |
| Issue published and recipient notified | LI row, `community_issue_published`, one `local_notices` row per eligible subscriber, `local_notifications_created` for the delivery group |
| Neighbor observes, edits, disputes or withdraws | One scoped contribution with creation/update time and revision, `community_contribution_created` or `community_contribution_updated` |
| Officer accepts, assigns or corrects | Incident work, `assignment_accepted`, `officer_assigned` or `officer_decision`, original recommendation and private owner notice |
| Clarification requested and answered | `clarification_requested`, linked private message and `clarification_received` for the first JanVaani reply |
| Incident link, repair and reopening | `incident_linked` / `incident_unlinked`, `status_updated`, `resolution_submitted`, feedback and `complaint_reopened` |

Community publication requires a signed-in reporter's explicit invitation, a known locality, a routed infrastructure category and a non-emergency assessment. The issue uses a fixed category label and a general directory locality. It excludes private complaint text, exact coordinates, free-text address, messages, aliases and unreviewed media. Eligibility is checked again on every issue and image read. A pause, locality change, safety escalation or officer hold can revoke access. Only a scoped officer can clear the normalized intake image for sharing after inspecting it for identifying content. Keep photos with sensitive details private.

Counts describe unverified observations. A supervisor can recognize a useful, individually reviewed comment or photograph after verified closure. The private Jan Samman ledger awards one point per contributor and incident, regardless of the observation type. An edit, withdrawal, disqualifying verification or reopening removes current eligibility. Acceptance alone does not add points. Department scorecards continue to use their existing operational rules.

## Configuration and recovery

| Capability | Configuration and behavior |
|---|---|
| Text and image assessment | Existing model configuration plus `TRIVENI_VISION_ENABLED=1` and an approved, image-capable OpenAI-compatible or Anthropic endpoint. The normalized image and report reach the configured model. The bounded schema separates visual clues from text quotations, routing and urgency. Missing configuration or provider failure retains the receipt for officer review. A contract test exercises image input and validated observations. An actual provider has not analyzed a photo in this evaluation. [Image input documentation](https://developers.openai.com/api/docs/guides/images-vision) |
| Device push | Set `TRIVENI_WEB_PUSH_ENABLED=1`, the matching base64url application-server public key in `TRIVENI_VAPID_PUBLIC_KEY`, its private key in `TRIVENI_VAPID_PRIVATE_KEY`, and a valid contact URI in `TRIVENI_VAPID_SUBJECT`. Keep the private key in server secrets. Phone 2 needs a supported HTTPS browser, an active service worker, an opted-in locality and permission granted through **Enable device notifications**. The adapter supports the configured FCM, Mozilla and Apple push-service hosts. Edge subscriptions using a different push service require another approved adapter host. [Browser Push API](https://developer.mozilla.org/en-US/docs/Web/API/Push_API) · [Python Web Push library](https://github.com/web-push-libs/pywebpush) |
| Push delivery evidence | A database job links a notice and device. The worker rechecks eligibility, retries transient failures and removes expired provider subscriptions. A provider acceptance records `provider_accepted`. The worker sends an opaque issue reference and notice ID. The OS notification opens the authorized issue. Device enrollment is bound to the current account session. Sign in and enable device notifications again after expiry or logout. Actual OS delivery requires testing on the target handset. |
| Interrupted upload or analysis | Keep the form and retry the same submission after reconnecting. Same-key replay returns the original receipt. A conflicting attachment is rejected. The server reclaims abandoned analysis leases. |
| Foreground connection interrupted | Return to the app or reconnect. The cursor check and refresh recover durable notices. If device permission was denied, continue with the foreground inbox. |
| Lost sign-in | Sign in again with the original alias. The reporter's account restores its receipts. A deep-linked LI requires a currently eligible signed-in account. |
| Other integrations | JanVaani private communication, consented WhatsApp, authorized departmental email, meetings, map layers, SLA, feedback and leaderboards use the existing receipt/incident workflow. Provider-specific availability and government permissions are documented in the [pilot readiness matrix](PILOT.md). |

## Verification and measured timings

**72 automated tests passed** in the full Python suite. Five local-activity tests cover scoped access, moderation, original photo isolation, opt-out, idempotent replay, provider failure, rerouting, clarification, verified closure, recognition, reopening and the Web Push adapter. Push provider acceptance and image-provider output in those adapter tests use controlled transports. The browser acceptance run uses real HTTP, image upload, login, persistent storage, the built frontend and the rules fallback. It uses no mocked notice or grievance response.

The three-session browser test exercised two mobile-sized Edge contexts and a separate desktop context. It checked the stored original byte-for-byte, a single TC, one neighbor contribution, a private evidence download, authorized notifications, a temporarily offline neighbor, all three page reloads a backend process restart on the same DB and a reset of the isolated workspace. Additional browser suites passed for Hindi media intake, department operations, cross-role messaging and authorized map layers.

| Elapsed time in milliseconds | Local run 1 | Local run 2 | Final build |
|---|---:|---:|---:|
| Upload request to durable receipt response | 37 | 149 | 28 |
| Intake audit to rendered staff alert | 572 | 265 | 587 |
| Intake audit to rendered local alert | 89 | 768 | 138 |
| Community contribution to rendered officer evidence | 687 | 125 | 586 |
| Officer acceptance to rendered reporter status | 262 | 272 | 238 |
| Intake audit to recorded fallback analysis | 47 | 170 | 40 |

The latency probe timestamps database audit entries and browser DOM changes on the same machine. The upload duration includes transport and the committed response. Run 2 shared the host with other browser suites. The rehearsal target is two seconds for foreground delivery on a healthy local connection. These individual observations do not establish a production percentile, a mobile-network SLA, model latency or background-push delivery time.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
$env:TRIVENI_TEST_BROWSER = 'msedge'
.\.venv\Scripts\python.exe tests/e2e_community.py
```

### Administrator database proof

Prefer the administrator's redacted browser trace during a presentation. The following read-only queries are for an authorized operator using a read-only database connection and a bound `:receipt` parameter.

```sql
SELECT c.id, u.reference AS reporter, c.incident_id, c.stage, w.status,
       json_extract(c.current,'$.suggested_department') AS department,
       p.evidence_id, p.mime, length(p.original) AS photo_bytes, a.state AS photo_analysis
FROM triage_cases c LEFT JOIN citizen_wallet cw ON cw.case_id=c.id
LEFT JOIN citizen_identity u ON u.alias=cw.alias
LEFT JOIN incident_work w ON w.incident_id=c.incident_id
LEFT JOIN intake_photos p ON p.case_id=c.id LEFT JOIN photo_assessments a ON a.case_id=c.id
WHERE c.id=:receipt;

SELECT i.id AS issue, k.id AS observation, u.reference AS contributor, k.kind, k.state, k.revision
FROM local_issues i LEFT JOIN local_contributions k ON k.issue=i.id
LEFT JOIN citizen_identity u ON u.alias=k.alias WHERE i.case_id=:receipt;

SELECT n.id, n.event, n.action, u.reference AS recipient, n.seen
FROM local_issues i JOIN local_notices n ON n.issue=i.id JOIN citizen_identity u ON u.alias=n.alias
WHERE i.case_id=:receipt ORDER BY n.id;

SELECT seq, at, action FROM triage_log WHERE case_id=:receipt ORDER BY seq;
```

### Implementation inventory and outstanding acceptance

| Area | Primary files and models |
|---|---|
| Storage and privacy | `server/migrations/019_local_activity.sql`, `020_observation_recognition.sql`, `server/community.py`, `server/intake_source.py`, `server/system_overview.py`. Local preferences, issues, versioned contributions, notices, push devices/jobs, original photos, photo assessments and recognition awards. |
| Shared lifecycle | `server/cases.py`, `model.py`, `operations.py`, `communications.py`, `notifications.py`, `notice_feed.py`, `contributions.py`, `main.py`, `limits.py`. |
| Foreground and background delivery | `src/lib/live.ts`, `workflow.ts`, `src/components/NotificationBell.tsx`, `server/web_push.py`, `scripts/worker-template.js`. |
| Participant screens | `src/screens/Community.tsx`, `Report.tsx`, `Citizen.tsx`, `CitizenAccount.tsx`, `CaseHistory.tsx`, `Department.tsx`, `CaseQueue.tsx`, `DatabaseOverview.tsx`, `Communications.tsx`, `Performance.tsx`, `Rank.tsx`, `WorkspaceViews.tsx`, `src/App.tsx`, `src/portal.css`. |
| Reproduction | `scripts/community_demo.py`, `community_preflight.py`, `tests/test_local_activity.py`, `tests/e2e_community.py`, [OpenAPI](openapi.json), [physical schema](database-schema.sql). |

Physical acceptance remains open. No handset was attached over ADB, no approved reachable staging origin was supplied, and the local environment had no VAPID configuration. A real photo taken with a handset, camera/GPS permissions, delivery on a locked Android phone, connectivity across independent mobile networks and an authorized paid vision-provider evaluation still need direct observation. No production migration, deployment or external notification was performed during implementation.
