# Chat / JanVaani and department reports

For the current five cases, receipt IDs and Railway presenter sign-in, see the [jury recording guide](../JURY_DEMO.md).

## Earlier local channel walkthrough (v1)

Run these commands from the repository root in PowerShell. The seed creates a private, loopback-only workspace with five featured incidents, the existing twelve related reports and the separate nearby incident. The same path reuses the recording and preserves subsequent changes. The launcher removes provider credentials from its process. Keep its directory private because it contains synthetic account credentials.

```powershell
.\.venv\Scripts\python.exe -m scripts.jury_showcase --workspace "$env:TEMP\triveni-jury-channels-v1" --seed-only
.\.venv\Scripts\python.exe -m scripts.jury_showcase --workspace "$env:TEMP\triveni-jury-channels-v1" --port 5176
```

1. Open the local workspace and expand **Demo environment** in the header. Select one of the five named incidents. The launcher signs the browser into a synthetic citizen account and loads its private receipts. [Local jury workspace](http://localhost:5176/#messages)
2. Open **Incident Map** from the receipt for the reported pin and the distance to the matching public demonstration facility. **Chat / JanVaani** opens the conversation. On a phone, select the **JanVaani** tab for communication services. On the water receipt, expand **WhatsApp update history** for the explicitly simulated notification.
3. Open **Demo environment → Exercise supervisor**, then select the same incident. Open **Department PDF and delivery history** to preview or download a version. The separate **Water desk** shortcut is scoped to the existing rural water exercise. **Reports and Audit** provides a department-level PDF for the selected period.
4. Publish a department update in **Messages → Department Updates**. Switch back using **Demo environment → Citizen view**, select the incident and open its conversation. Staff updates and citizen replies share the same receipt and parent incident.
5. The regular app uses **Staff sign in** and the credential issued by its administrator. The private jury role switch exists only in the loopback showcase launcher.

| Featured incident | Language | Directory desk | Recorded state |
|---|---|---|---|
| Broken water pipeline | Awadhi | TRV-water-urban | In progress, linked second receipt, simulated WhatsApp update |
| Damaged electricity pole | Hindi | TRV-power | High-priority clarification and human review |
| Dangerous pothole | Hinglish | TRV-roads | Assigned for inspection |
| Uncollected residential waste | Bhojpuri | TRV-sanitation | Verified after field evidence and citizen feedback, contribution reviewed |
| Collision obstructing traffic | English | TRV-police | Escalated, with required TRV-health consultation and direct access to 112 |

## Acceptance results

| Feature | Status | Test performed | Actual result | Remaining configuration |
|---|---|---|---|---|
| Citizen chat and JanVaani | PASS | Browser at 1440 px and 390 px, both deep links, private audio and official text | Staff played the submitted recording and the citizen read the staff update | Physical Android and microphone hardware were outside this run |
| Showcase and seed | PASS | Two seed runs, restart and checks on five receipt, staff, map and PDF APIs | Five distinct parents and directory desks; existing twelve-plus-one scenario retained | Local jury launcher |
| New complaint | PASS | Fresh browser submission through receipt, map, staff, chat and PDFs | Persisted water case, rules fallback, generated initial brief and notification | Configured AI API for live inference |
| Department reports | PASS | Protected PDF preview/download and scoped summary tests, embedded Devanagari mapping checks | Initial, progress and aggregate documents generated; wrong desk denied | Production release |
| WhatsApp adapter | PASS | Signed inbound, normal clarification, duplicate SID, pairing, consent, callback tests | One case; private receipt and opt-out respected; older callback could not downgrade delivery | Independent live verification below |
| External WhatsApp and telephone | REQUIRES CONFIGURATION | Account and deployed public API inspection, isolated signed Voice and WhatsApp requests | Account active, sender approval unverified, Railway reports WhatsApp unconfigured | Approved/joined sender, HTTPS webhook, consenting handset; provisioned Voice number for calls |
| Department email | SIMULATION ONLY | Isolated SMTP transport, attachment checks, accepted/delivered distinction, retry and periodic summary | Minimized PDF attached, deduplicated jobs, receipt persisted | Authenticated SMTP, approved test mailbox, optional provider callback bridge |
| Build and persistent startup | PASS | Production build, volume startup/restart regression and existing receipt recovery | Build succeeded; injected Railway-style volume and startup guard passed locally | Authorized production release and volume verification |

## Railway service variables

Set backend variables in **production → triveni → Variables**. Use the existing volume mount and database filename shown in the service. The deployed API and application use the same origin. The sample environment file documents optional settings. [Environment reference](../.env.example)

| Purpose | Variables and values |
|---|---|
| Persistent SQLite | Keep the existing absolute `TRIVENI_DATA_DB`. Railway supplies `RAILWAY_VOLUME_MOUNT_PATH` and `PORT`. Leave `TRIVENI_INITIALIZE_EMPTY_VOLUME` unset or `0` on an existing database. |
| HTTPS and SPA | `PUBLIC_BASE_URL=https://triveni-production.up.railway.app`, `TRIVENI_PUBLIC_ORIGIN=https://triveni-production.up.railway.app`. Leave `VITE_TRIVENI_API` empty for same-origin deployment. |
| Staff | Distinct, private `TRIVENI_OFFICER_TOKEN`, `TRIVENI_REVIEWER_TOKEN`, and directory-scoped accounts in `TRIVENI_DESK_ACCOUNTS` as required. |
| AI | `TRIVENI_LLM_PROVIDER=openai_compatible`, `OPENAI_API_KEY`, `OPENAI_MODEL`; a compatible endpoint can instead set `TRIVENI_LLM_BASE_URL`, `TRIVENI_LLM_API_KEY`, `TRIVENI_LLM_MODEL`. Optional `TRIVENI_LLM_REVIEW_MODEL`. |
| Speech | For server transcription set `TRIVENI_STT_API_KEY` and optionally `TRIVENI_STT_MODEL`. For synthesized status audio set `TRIVENI_TTS_API_KEY`, `TRIVENI_TTS_MODEL`, `TRIVENI_TTS_VOICE`, and supported `TRIVENI_TTS_LANGUAGES`. |
| WhatsApp | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM` (or existing `TWILIO_WHATSAPP_NUMBER`), `TRIVENI_WHATSAPP_MODE=sandbox` or `production`. Set `TRIVENI_CHANNEL_SECRET` to a stable secret of at least 32 characters. It protects existing channel identities and encrypted addresses. |
| Templates and sandbox | `TWILIO_WHATSAPP_UPDATE_TEMPLATE_SID`, `TWILIO_WHATSAPP_REMINDER_TEMPLATE_SID`. Use provider-approved HX identifiers with the receipt reference as variable 1. For sandbox set `TRIVENI_WHATSAPP_SANDBOX_JOIN` to the exact join instruction displayed by your account. |
| Telephone | `TRIVENI_VOICE_INBOUND_NUMBER` is the provisioned E.164 number. Set `TRIVENI_TWILIO_WEBHOOK_URL` to the full Voice URL below, `TWILIO_AUTH_TOKEN`, `TRIVENI_CHANNEL_SECRET`, and optionally `TRIVENI_CALL_LANGUAGE`. Optional `TRIVENI_ASSISTANCE_NUMBER` is a separately authorized transfer destination. |
| Test email | `TRIVENI_SMTP_HOST`, `TRIVENI_SMTP_PORT` (STARTTLS, usually 587), verified `TRIVENI_SMTP_FROM`, provider-issued `TRIVENI_SMTP_USER` and `TRIVENI_SMTP_PASSWORD`, and a consenting `TRIVENI_SMTP_SANDBOX_TO`. Set `TRIVENI_GOV_EMAIL_AUTHORIZED=0` and leave `TRIVENI_APPROVED_DESK_EMAILS={}` for the hackathon. |
| Reminders and delivery | `TRIVENI_REMINDER_HOURS=24` controls repeat overdue notices; optional `TRIVENI_DEPARTMENT_SUMMARY_DAYS` enables completed UTC reporting intervals of 1–366 days (`0` disables). `TRIVENI_DELIVERY_WEBHOOK_SECRET` authenticates a configured email delivery-confirmation bridge. |

### Diagnose a deployment that reports WhatsApp unconfigured

In the deployed `a6f5480` release, `server.twilio_wa.mode()` requires all six checks to pass. The configured mode must be exactly `sandbox` or `production`. Both the Account SID and Auth Token must contain a value. The raw channel secret must be at least 32 characters. The selected sender must normalize to a valid WhatsApp number, and the selected origin must start with `https://`. That release chooses each primary variable before trimming whitespace and only considers the two explicit origin settings. [Deployed backend source](https://github.com/vanshikacs/triveni/blob/a6f5480b0a824894b28dd6131a3ccd9bdb8c47ab/server/twilio_wa.py#L29-L40)

After deploying the change to the production service, run this command in its running container (Railway SSH). The command uses the same configuration checks as the public status endpoint. It prints variable names, presence and validation states, the selected source names, blocking settings and the deployed Git commit when available. Exit code 0 means the configuration passed. Exit code 1 means a configuration check failed.

```sh
python -m server.whatsapp_config
```

From the repository on Windows, run `.\.venv\Scripts\python.exe -m server.whatsapp_config --env-file .env` to check local defaults. Process variables take precedence. The word `present` means a value passed local validation. Twilio verifies the account/token pairing and sender ownership when a request reaches the provider.

| Required check | Accepted configuration |
|---|---|
| Account | `TWILIO_ACCOUNT_SID` starts with `AC` followed by 32 hexadecimal characters. Use the Account SID that owns the Sandbox. |
| Authentication | `TWILIO_AUTH_TOKEN` is that account’s Auth Token, supplied as printable ASCII without whitespace. |
| Sender | `TWILIO_WHATSAPP_FROM` takes precedence over `TWILIO_WHATSAPP_NUMBER`. Use a plus sign and 7–15 digits starting with a nonzero digit, optionally prefixed with `whatsapp:`. For the Twilio Sandbox the sender is `whatsapp:+14155238886`. |
| Mode | Set `TRIVENI_WHATSAPP_MODE=sandbox` for the Sandbox. The other supported mode is `production` for an approved sender. The backend trims surrounding whitespace and accepts either letter case. |
| Channel identity | `TRIVENI_CHANNEL_SECRET` contains at least 32 characters and some non-whitespace content. Retain the exact existing secret for encrypted addresses and receipt ownership. |
| Callback origin | Set both `PUBLIC_BASE_URL` and `TRIVENI_PUBLIC_ORIGIN` to `https://triveni-production.up.railway.app`. WhatsApp uses the first nonblank setting in that order. Use an HTTPS origin with just the host, optional port and optional trailing slash. |

When both origin settings are blank, the backend can use the service’s `RAILWAY_PUBLIC_DOMAIN` in a Railway environment. An invalid nonblank primary setting is reported as a blocker. The signature validator reconstructs the external URL using the selected origin, the request path and the original query string. Use the same public hostname in Twilio Console. [Railway-provided variables](https://docs.railway.com/variables/reference)

The Sandbox join instruction controls what the portal displays to the tester. The two template SIDs apply to eligible outbound messages outside the customer-service window. Telephone, SMTP, AI, Meta WhatsApp and frontend settings are independent of the Twilio WhatsApp mode. A successful test on your laptop checks only your laptop’s environment.

After the release, compare the diagnostic’s `deployed_commit` with the intended GitHub commit. Open the public status endpoint and confirm `mode` is `sandbox` and `open_url` points to the configured sender. Then join the Sandbox and test one inbound and one outbound message with a consenting tester. [Live status](https://triveni-production.up.railway.app/api/janvaani/twilio/status) · [Citizen messages](https://triveni-production.up.railway.app/#messages)

## Connect and verify WhatsApp or Voice

1. In Twilio Console, open **Messaging → Try it out → Send a WhatsApp message** for a sandbox. Copy the displayed sender and join instruction; have the consenting tester send the instruction from their own WhatsApp account. For production, open **Messaging → Senders → WhatsApp Senders** and verify the approved sender for this same Account SID. [Twilio sandbox setup](https://www.twilio.com/docs/whatsapp/sandbox)
2. In **Sandbox settings** or the production sender configuration, enter the following URL under **When a message comes in** and choose **HTTP POST**. Configure the exact public origin above so signature validation uses the same HTTPS URL Twilio signs. [Twilio request validation](https://www.twilio.com/docs/usage/security)
3. Outbound requests supply their own status callback URL. Keep the `job` and `ref` query parameters generated by the application. Use **Monitor → Logs → Messaging** to compare provider status to the receipt's WhatsApp history. API acceptance, provider delivery, and a confirmed read have separate states. [Twilio delivery callbacks](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status)
4. From the joined or approved test account, send a fictional issue in the tester's language, reply to the clarification in natural language, then send **YES** or **हाँ**. Check the returned tracking reference in staff. **UPDATES ON** enables updates for the WhatsApp case, **STATUS** reads the latest case, and **STOP** disables updates. **WEB** generates a private ten-minute code that can be redeemed under **Open a WhatsApp complaint here**.
5. For a website complaint, expand **Receive updates on WhatsApp** during submission or in **My Complaints**. Enter an Indian mobile number or international number with its country code and tick the complaint consent box. After registration choose **Create verification code**, send **LINK** and the code from the same number within ten minutes, then choose **Check verification**. The verified receipt enables updates. The citizen can disable them in that panel or send **STOP** for all WhatsApp updates. Send **UPDATES ON** followed by the case ID to re-enable a specific verified receipt.
6. For Voice, set the provisioned number's **A call comes in** webhook to the telephone URL using HTTP POST. An authorized tester can call, describe a fictional report, confirm with 1 and request status with 2. The shared case API persists confirmed reports.

| Endpoint | Public HTTPS URL |
|---|---|
| WhatsApp inbound, POST | `https://triveni-production.up.railway.app/api/janvaani/twilio/inbound` |
| Private website receipt claim, POST (called by the portal with the one-time code) | `https://triveni-production.up.railway.app/api/janvaani/twilio/claim` |
| Per-message status callback, POST | `https://triveni-production.up.railway.app/api/janvaani/twilio/delivery?job=<outbox-id>&ref=<generated-lease>` |
| Telephone intake, POST | `https://triveni-production.up.railway.app/api/janvaani/telephone` |
| Email delivery-confirmation bridge, POST | `https://triveni-production.up.railway.app/api/officer/notifications/delivery-confirmation` |
| Public channel configuration, GET | `https://triveni-production.up.railway.app/api/janvaani/twilio/status` |

## WhatsApp lifecycle release check

The existing Dockerfile installs the new module and additive database migration 015 at the next application startup. Release the committed changes to the existing production service. Preserve the current volume, database path, channel secret and working Sandbox variables. No additional Railway variable is required for an in-window Sandbox demonstration. The existing variable table above gives the exact origin, sender and webhook settings. Run `python -m server.whatsapp_config` in the deployed container and check the deployed SHA and the public mode after redeployment.

1. Use a consenting tester who has joined this specific Sandbox. Register a fictional web complaint, bind the tester’s number and opt in. From WhatsApp, create a second fictional complaint, answer the clarification and confirm registration. Send **UPDATES ON** to enable notifications and **WEB** to claim the private website receipt. Compare each ticket ID in My Complaints and the authorized staff inbox.
2. Accept the assignment and record progress. Publish a **Department Update** on a shared incident. Check that each opted-in receipt has its own queued notification. Only the original published update supplies message text. Private citizen-visible conversations generate a generic receipt alert. Staff-only notes do not enter the notification list.
3. Open **Department PDF and delivery history → Citizen WhatsApp delivery** in the staff case. Compare the ticket on the actual tester’s phone with the signed callback state. API acceptance, sent, delivered and read are distinct. Record live receipt only after the tester sees the message.
4. Submit evidence and report resolution. The tester answers **YES** or **NO** and supplies their actual rating from 1–5. For **NO**, include what still needs repair after the rating. With several outstanding requests, add the case ID to YES or NO. Feedback follows the web workflow, including reopening a disputed repair and requiring all affected receipts to confirm shared closure.
5. Disable updates, publish another progress event and verify opt-out. Check overdue examples on an isolated test database. First review uses the directory's demonstration policy. Routine repair reminders use the configured repair hours from receipt. The scheduler checks every five minutes, issues one approaching reminder in the last hour, and deduplicates overdue notices within each configured repeat interval. Resolution and closure suppress outstanding repair reminders.

After 24 hours from the sender’s last inbound message, the Sandbox keeps complaint notices on the website. Its stock appointment, order and verification templates serve other purposes. With an approved production sender, configure the two existing template SIDs for the correct civic update and reminder text. TRIVENI checks the account, WhatsApp approval, UTILITY category, text type and single case-reference variable against the Content API before sending. Provider refusal and an unavailable template are visible in delivery history. [Twilio Sandbox window and templates](https://www.twilio.com/docs/whatsapp/sandbox) · [Twilio Content approval API](https://www.twilio.com/docs/content/content-api-resources)

Run the backend suite with `python -m unittest discover -s tests`, then `npm run build`. Run `python tests/e2e_wa_updates.py` and `python tests/e2e_operations.py` against the built assets. Set `TRIVENI_TEST_BROWSER=msedge` when using installed Edge. These checks use temporary databases, synthetic accounts and isolated transports. The shared-incident test reuses five existing blue-gate receipts.

| Release files | Change |
|---|---|
| `server/migrations/015_wa_lifecycle.sql`, `server/cases.py` | Add consent and feedback-prompt records, recover historical prompts with matching repair evidence, and record reviewed routing changes. |
| `server/janvaani.py`, `server/twilio_wa.py`, `server/wa_lifecycle.py` | Bind and verify numbers, scope consent to a receipt, validate templates, process replies and expose authorized delivery history. |
| `server/communications.py`, `server/notice_feed.py`, `server/notifications.py`, `server/operations.py` | Share public milestones with each affected receipt, schedule reminders and use the same feedback and closure rules on both channels. |
| `src/components/WhatsAppUpdates.tsx`, `src/components/IncidentBrief.tsx`, `src/screens/JanVaani.tsx`, `src/screens/Report.tsx`, `src/screens/CaseHistory.tsx` | Add citizen consent and tracking controls, with scoped delivery indicators in the officer case. |
| `tests/test_final_workflow.py`, `tests/e2e_wa_updates.py` | Exercise the webhook, outbox, approval checks, shared incident, feedback and browser workflow. |
| `.env.example`, `docs/CHANNEL_RELEASE.md` | Document existing service settings, local verification and the live demonstration. |

## Verify an authorized PDF email

Use a staging service with a synthetic report and the SMTP test mailbox settings above. A valid departmental assignment queues the initial brief. Acceptance, progress, escalation, transfer, resolution and reopening can queue updated versions. Staff can inspect the snapshot in the incident's **Department PDF and delivery history**. The authorized email attachment contains minimized structured fields; private conversation and field evidence stay behind staff sign-in.

After configuring SMTP, choose **Retry delivery** on the relevant failed or previously unconfigured notice. Verify the received PDF and Message-ID in the test inbox. SMTP acceptance is recorded separately from staff acknowledgment. For provider-confirmed delivery or bounce, a trusted adapter must validate the provider webhook and submit JSON with `notification_id`, `case_id`, and `outcome` (`delivered` or `bounced`) to the bridge. It signs the Unix timestamp, a period, and the exact raw JSON body using HMAC-SHA256 hex and sends `X-Delivery-Time` and `X-Delivery-Signature`. An interrupted delivery with uncertain acceptance requires reconciliation before another send.

## Verification and deployment

```powershell
npm.cmd run build
.\.venv\Scripts\python.exe -m unittest discover -s tests
$env:TRIVENI_TEST_BROWSER='msedge'
.\.venv\Scripts\python.exe tests/e2e_consolidation.py
.\.venv\Scripts\python.exe tests/check_showcase_channels.py --port 5176
```

The browser check submits a fresh complaint, checks its receipt and map, plays an uploaded audio reply as staff, publishes a department update and reads it as the citizen. It previews and downloads the incident PDF and downloads a scoped department summary. The five-case check verifies distinct parent incidents, correct departments, public demonstration office distances, staff and citizen views, private and official threads, protected PDFs and embedded Devanagari character mappings.

For release, back up the existing volume consistently and record the service’s current deployment and database path. Apply the approved commit through the existing Dockerfile service. Check the JSON health response, confirm the existing receipt still opens, and repeat after a restart. Keep jury seeding on a separate local workspace. [Railway release procedure](../DEPLOYMENT.md)

The production OpenAPI schema for commit `a6f5480` included the WhatsApp inbound, delivery and private receipt-claim POST routes. The service reported healthy and its WhatsApp status was `unconfigured`. The signed WhatsApp, Voice, callback and SMTP exercises used isolated transports. Live sender ownership, Sandbox membership, the Console webhook and external delivery require a provider-side check.
