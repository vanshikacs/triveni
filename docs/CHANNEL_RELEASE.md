# Chat / JanVaani and department reports

## Local jury walkthrough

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

## Connect and verify WhatsApp or Voice

1. In Twilio Console, open **Messaging → Try it out → Send a WhatsApp message** for a sandbox. Copy the displayed sender and join instruction; have the consenting tester send the instruction from their own WhatsApp account. For production, open **Messaging → Senders → WhatsApp Senders** and verify the approved sender for this same Account SID. [Twilio sandbox setup](https://www.twilio.com/docs/whatsapp/sandbox)
2. In **Sandbox settings** or the production sender configuration, enter the following URL under **When a message comes in** and choose **HTTP POST**. Configure the exact public origin above so signature validation uses the same HTTPS URL Twilio signs. [Twilio request validation](https://www.twilio.com/docs/usage/security)
3. Outbound requests supply their own status callback URL. Keep the `job` and `ref` query parameters generated by the application. Use **Monitor → Logs → Messaging** to compare provider status to the receipt's WhatsApp history. API acceptance, provider delivery, and a confirmed read have separate states. [Twilio delivery callbacks](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status)
4. From the joined or approved test account, send a fictional issue in the tester's language, reply to the clarification in natural language, then send **YES** or **हाँ**. Check the returned tracking reference in staff. **UPDATES ON** enables updates for the WhatsApp case, **STATUS** reads the latest case, and **STOP** disables updates. **WEB** generates a private ten-minute code that can be redeemed under **Open a WhatsApp complaint here**.
5. For a web-originated receipt, open **Chat / JanVaani → Number verification and update preferences**, generate a code, send **LINK** and that code from WhatsApp, refresh verification, then enable the receipt's update preference. Generate a staff milestone and compare the signed callback with the WhatsApp history. Outside the customer-service window, missing templates leave the in-app record available with a recorded external limitation.
6. For Voice, set the provisioned number's **A call comes in** webhook to the telephone URL using HTTP POST. An authorized tester can call, describe a fictional report, confirm with 1 and request status with 2. The shared case API persists confirmed reports.

| Endpoint | Public HTTPS URL |
|---|---|
| WhatsApp inbound, POST | `https://triveni-production.up.railway.app/api/janvaani/twilio/inbound` |
| Per-message status callback, POST | `https://triveni-production.up.railway.app/api/janvaani/twilio/delivery?job=<outbox-id>&ref=<generated-lease>` |
| Telephone intake, POST | `https://triveni-production.up.railway.app/api/janvaani/telephone` |
| Email delivery-confirmation bridge, POST | `https://triveni-production.up.railway.app/api/officer/notifications/delivery-confirmation` |
| Public channel configuration, GET | `https://triveni-production.up.railway.app/api/janvaani/twilio/status` |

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

The public production API reported healthy with AI configured and WhatsApp unconfigured. Its OpenAPI schema included both WhatsApp POST routes. The local Twilio account check returned active; the sender lookup returned HTTP 401. Provider approval, sandbox membership and the console's actual webhook setting remain unverified. The signed WhatsApp, Voice, callback and SMTP exercises used isolated transports. A provisioned recipient and mailbox are required to verify external delivery.
