# UP RISE • public release and physical acceptance

## Install Android 1.3 and open the three devices

Install [the signed APK](../TRIVENI-AI.apk) as an **update** on both phones using the same Android user and default browser. The application ID is `app.shecodes.triveni`, version code 4. Keep the existing app and browser site data to preserve valid sessions. A fresh installation opens the protected Railway workspace automatically. An update preserves an explicitly selected workspace. To change it, exit the browser view, choose **Change workspace → UP RISE presentation**, and confirm the presentation banner.

1. On each phone, unlock the browser gate with username **presenter** and the privately issued gate password. On the presenter laptop the handset-only credential sheet is `%TEMP%\triveni-up-rise-presenter\handset-access.txt`. It contains the gate and the central officer PIN. Keep this file private.
2. Each citizen opens **Profile → Create a new account**, chooses an independent alias (2 or more characters) and a passphrase or PIN (4 or more), and saves their recovery code privately. Register each alias once. An existing citizen can select **Sign in**. After a browser restart, a valid remembered account and its receipts return automatically.
3. On each signed-in profile open **Choose your locality and enable device notifications**. Select **Lucknow Municipal Corporation**, tap **Receive local updates**, then tap **Enable device notifications** and grant browser and Android notification permission. Confirm the subscribed locality on both phones.
4. On the laptop, unlock the same gate, enter **12345**, and click **Open workspace**. Keep **Central grievance intake** open. If an older roads session is already open, select **Switch to central intake with your demo PIN**. [Laptop officer URL](https://triveni-production.up.railway.app/presentation/#desk)
5. Lock B. On A, start **Report an issue**, take a fresh road photograph, choose the shared locality, opt into **Invite local observations**, and submit once. Record the TC. Tap B's Android notification, record the LI, and submit an observation. Open the corresponding laptop notification, match the description, original photograph, location, assessment and observation, and accept while A is locked. Tap A's update and match its TC.
6. Keep A signed in and submit “The pipe is broken.” Record the second TC and check that both cases remain independently visible. Then have B upload a new sanitation photograph and A contribute. Submit an electricity complaint and an ambiguous complaint. Verify the central queue lists all five and that the ambiguous case remains visible before assignment.
7. Put one phone on mobile data and the other on a separate network. Background, lock, unlock and reopen each app, then change networks. Check the same aliases, existing receipts and pending notices. Refresh all three devices at the end. For each TC use a separate authorized administrator session in **System health → Database overview → Trace receipt** to match its incident, owner, attachment, assessment, notices and officer action. Record models, networks, TC/LI references and actual lock-screen delivery results.

The app displays **UP RISE · Presentation workspace** inside the protected service. The public portal has its own database. The public-facing operational staff and the presentation officer have separate credentials. Community notifications expose the shareable local issue and its LI reference. The reporter's private status notification opens the corresponding TC.

## Deployment and acceptance evidence for 1.3

On 20 December 2026, the live API and frontend served version 1.3 from application revision `c2795604d43301f526df3476e892464982905f8e`. The signed APK SHA-256 is `7202ec856a98a4d2fbdac2a21ba113a81d237f5bdcc6ff4386558a31bf83832d`. The Android release build checked alignment, APK v2/v3 signatures, manifest version code and continuity with the v1.2 signer. [Live release identity](https://triveni-production.up.railway.app/api/release)

Two citizens registered new accounts through the live Profile form, opted into Lucknow and registered two independent Chrome push subscriptions. The laptop's central desk received and individually opened all five staff notifications without a manual refresh. Both original uploaded photographs matched the stored bytes. The authorized receipt trace verified five account-linked database records, five incident links, four community contributions and three officer acceptances. The test subscriptions were paused after the run.

| Citizen | Report | Verified live result |
|---|---|---|
| A | Road photograph | Roads desk, B's locality push and contribution, acceptance push to A |
| A after browser restart | Broken pipe | Urban water desk, B's locality push and contribution, separate receipt and acceptance push to A |
| B | Sanitation photograph | Sanitation desk, A's locality push and contribution, acceptance push to B |
| B | Electricity | Power desk, A's locality push and contribution |
| A | Insufficient information | Central desk notification and a persistent unassigned receipt |

All five cases remained visible on refresh. The public service retained the previously reported pipe receipt and the protected tenant excluded it. The protected tenant uses rules-based classification and officer photo review. Android camera capture, lock-screen delivery, taps and session behavior across the two physical phones' own networks remain for the handset checklist above.

## Verified v1.2 baseline

On 20 December 2026, Railway served v1.2 at application commit `667db93aa22945b46853139d6706b73499ba44c2`. The release API and served HTML agreed on SHA-256 `3c961bb83e050b92e4475ef724b160b54d8d117b8b2bb67c24b3aa3ed849cd2c`. Both phone accounts and the central officer use the protected presentation workspace. [Officer desk](https://triveni-production.up.railway.app/presentation/#desk) · [Public release identity](https://triveni-production.up.railway.app/api/release)

| Live check | Observation on v1.2 |
|---|---|
| Website and API | Community and staff sign-in rendered over HTTPS. API 2.0 advertised photo intake, both login routes, community contributions, Web Push enrollment, staff notices, live cursors and restricted receipt tracing. The entry bundle used the deployed origin for API requests. |
| Database | Readiness and the staff event feed passed. The protected database trace found four distinct account-linked cases, three community contributions and both officer acceptances. The stored road photograph matched the original uploaded bytes. |
| Integrations | The public service reports a configured text provider, officer review for photographs, and sandbox WhatsApp. The protected tenant delivered Web Push to two enrolled Chrome profiles. Android lock-screen delivery still needs handset evidence. |
| Presentation tenant | The gate challenged fresh browsers. The central PIN opened the protected intake desk. The central staff session was denied operational staff access and the tenant administrator overview. |
| APK | The signed v1.2 APK installed on an Android 15 emulator and opened the protected Railway URL. Physical handset acceptance is pending. |

## Account and session details

Both phones can register their own accounts. The existing `citizen_a` and `citizen_b` accounts are also available with their separate codes in the presenter's private `%TEMP%\triveni-up-rise-presenter\citizen-demo-codes.json`. The service setting `TRIVENI_PRESENTATION_CITIZEN_CODES` contains that JSON map. Public accounts retain the existing 12-character minimum.

A successful browser sign-in sets a workspace-scoped HttpOnly device cookie with a 30-day expiry. HTTPS deployments mark it Secure. Fresh tabs and browser restarts can recover the session and receipt wallet. Explicit sign-out or credential recovery revokes the session. The separate presenter gate can request another unlock after four hours. Use the gate credential at the browser prompt and the citizen's own PIN in the app.

**Staff sign in** opens the central grievance desk with the presenter-issued officer PIN. The desk shows one entry per stored presentation receipt, including reports awaiting classification or department assignment. The original department credentials keep their own scopes. The central officer can acknowledge unassigned intake and request clarification. Community notices require the reporter's invitation, a recognized public-infrastructure category, an eligible locality and a matching subscriber. Sensitive reports stay private.

Public guest reports remain accessible through their private receipts and authorized operational staff sessions. Use the protected workspace on both phones for a report intended for the demo officer.

## Activate the protected tenant

The HTTPS preflight authenticated both citizens, the central officer and the separate administrator. Schema 21, the citizen and staff event feeds and tenant Web Push configuration passed. Open the configured desk directly for the presentation. The provisioning steps below are for operators setting up an environment. [Officer desk](https://triveni-production.up.railway.app/presentation/#desk)

1. Deploy the reviewed protected-presentation revision to the existing Railway service. Retain its existing database path, persistent volume and replica count. No production migration, reset or volume initialization is needed for the PIN feature.
2. Privately open `%TEMP%\triveni-up-rise-presenter\presentation-private.json` on the presenter laptop. Import its four keys into that Railway service's private variables. The file contains the independent gate credential, operator-selected PIN and dedicated account credentials. Use the private variables editor. Keep it out of Git, build arguments, screenshots and public issue text. A Windows CurrentUser encrypted backup is in `%LOCALAPPDATA%\TRIVENI\UP-RISE\presentation-tenant.dpapi`.
3. Redeploy with the settings. The existing service mounts the same product at `/presentation/`. A loopback worker holds a separate persistent SQLite database under `<production-db-filename>.up-rise/community.sqlite3` on the volume. Both phones and the officer must stay under this prefix. Its citizen accounts start with no complaints. Its Web Push identity is generated on the volume and reused on restart. The existing production staff credential and existing jury-workspace behavior are independent.
4. Run the two preflights below. Set `$commit` to the actual release or merge SHA deployed on Railway. The protected preflight must authenticate the two citizens, the central PIN officer and administrator, validate the media schema and foreground cursors, and report configured browser push.

```powershell
$root = Join-Path $env:TEMP 'triveni-up-rise-presenter'
$site = 'https://triveni-production.up.railway.app'
.\.venv\Scripts\python.exe -m scripts.verify_public_release --commit $commit --protected
.\.venv\Scripts\python.exe -m scripts.community_preflight --workspace $root --origin "$site/presentation" --presentation --commit $commit
```

The four-hour presenter gate is the username **presenter** and the strong access token from the private file. The officer PIN works only behind that gate, only as the presentation central intake officer, and only on the tenant login endpoint. It issues a normal one-hour staff session. The PIN cannot authorize an API request directly. Login requests are rate limited. The application rechecks role, department, geography and private receipt permissions. A separate administrator credential is required for the data overview.

At the public **Staff sign in** form, a five-digit demo PIN opens the protected central grievance queue when the tenant is enabled. First-time browsers prompt for the presenter gate. **Open protected officer PIN sign-in** opens the tenant directly if a browser suppresses the prompt. The PIN is sent to the tenant login endpoint and only the issued session is stored in the presentation workspace.

## On the two phones and laptop

| Device | Procedure and evidence to record |
|---|---|
| Both phones | Install the signed v1.3 APK as an update. Confirm the **UP RISE · Presentation workspace** banner. Unlock with the presenter credential once per browser and register separate accounts. |
| Phone B | Open **Local civic activity**, subscribe to Lucknow and enable device notifications. Grant Android and browser notification permission. Background and lock B before A submits. |
| Phone A | Enable device notifications. Open `/presentation/#report/photo`, grant camera permission, photograph a new public road issue, confirm its actual location and describe the visible damage. Enable **Invite local observations** and submit once. Record the TC receipt and displayed assessment source. |
| Phone B | Record the lock-screen arrival time. Tap the OS notification and record the LI reference. Submit a corroboration, disagreement or additional information. An officer must clear a photo for community sharing. Until then, B sees the safe issue description and may contribute or wait for clearance. |
| Officer laptop | Open `/presentation/#desk`, unlock the presenter gate, enter the issued PIN and select **Open workspace**. In the bell, open the notification for A's TC. Check the original photo, location, description, visual assessment or fallback, recommended department, related incidents and B's contribution. Clear a safe photo for sharing where appropriate. Accept with a reason. Assign or update progress. **Request clarification** returns a question to the citizen. **Transfer** requires an eligible department and reason. |
| All three | Lock A before acceptance. Record the arrival time, tap the acceptance notification and confirm the private TC. Verify B's LI shows **Accepted for processing**. Check the queue, map and incident timeline. Disconnect one device during an update, reconnect, refresh all three and reopen. Record the handset models, browser versions, networks, release SHA, TC, LI, timestamps and any failures. |
| Second submission | Keep the officer desk open. Leave A signed in and submit “The pipe is broken.” Confirm that both TC references remain visible, B receives the locality invitation and A receives the officer's decision. Repeat with a sanitation report and an ambiguous report. Verify that the ambiguous report appears before assignment. |
| Administrator | In a separate session, open the same tenant's **System health → Database overview → Trace receipt**. Enter A's new TC. Show its owner reference, photo metadata, actual analysis, routing, contributor, notices, incident and officer history. Keep unrelated records folded. A push provider acknowledgment and a visible phone notification are separate observations. |

If a browser loses its citizen session, reopen the notification link and sign in as its recipient. If the presenter gate has expired, reopen the protected URL and unlock that gate first. When push permission is denied, the bell and locality inbox still retrieve durable events. After an interrupted upload, retry with the same receipt. A closed or unavailable hosted model leaves the saved photograph available for officer review.

## Architecture and evidence

```mermaid
flowchart LR
  A[Citizen A] --> G[HTTPS presenter gate]
  B[Citizen B] --> G
  O[Central grievance officer] --> G
  G --> S[Same FastAPI application and scoped sessions]
  S <--> D[(Persistent presentation SQLite database)]
  S --> I[AI assessment and officer review]
  I --> D
  D --> N[Durable notices and live cursors]
  N --> P[Web Push to enrolled devices]
```

A single submission supplies evidence for triage, a private citizen receipt and a scoped officer queue. Community observations add evidence while the officer retains responsibility for routing and action. The audit trail can support a pilot alongside an existing grievance system. External government interoperability would require an authorized integration.

| Acceptance category | Evidence |
|---|---|
| Regression | 76 Python tests passed. All eight core browser suites passed, covering the community workflow, pilot, maps, operations, WhatsApp test transport, consolidated workspaces, responsive layouts and device recovery. Protected-PIN sign-in, hosted-jury restart and the legacy VERA, product and channel flows also passed. |
| Four-case mobile browser test | An officer received all four notifications on the live intake desk with no manual refresh. Road and water were accepted and remained visible together. Sanitation routed to its department and the fourth complaint remained visible without an assignment. A stayed signed in across a full browser restart. B received all three eligible locality invitations and A received both acceptance pushes. |
| PIN browser workflow | Three independent profiles completed submission → contribution → officer PIN → correct TC and original photo → acceptance. Refresh and tenant service restart preserved the records. The separate operational test database retained zero complaints. Cold sign-in recovered both the TC and LI destinations. |
| Web Push | Two enrolled desktop Chrome profiles received the actual locality and acceptance Web Push messages from the mounted tenant. The browser notification records contained the expected routes. Physical Android lock-screen delivery, taps, camera and independent mobile networks remain open. |
| Timing | One community run on this laptop over loopback measured 100 ms for the registration HTTP request, 101 ms from XHR send to the upload-completion callback, 97 ms to the fallback audit event, 184 ms to B's visible update, 727 ms to the staff update, 598 ms from contribution to officer update, 278 ms from acceptance to citizen update, and 108 ms for reconnect to the visible missed update. The intervals measure different start and end events. A separate PIN run with real desktop push took 119 ms from submit to receipt. These are single local observations. |
| Hosted AI | The configured local account could retrieve the model metadata. The previous eight inference requests returned HTTP 429, with zero validated hosted photo results. The historical response evidence does not identify the underlying credit or rate limit. Check the provider project's billing and limits. The new adapter records recognized provider error codes in the restricted trace and stops immediately on HTTP 429. A new billed image evaluation needs capacity and authorization. [OpenAI error codes](https://developers.openai.com/api/docs/guides/error-codes) |
| Offline AI | All four public photos produced a structured assessment. The bin and unrelated apple matched their expected category. The road and tube are now recorded as visible context alongside an inconclusive fault assessment. The model missed the pothole and leak. |

The existing [three-device guide](THREE_DEVICE.md) includes receipt-scoped read-only SQL queries. The local [release workflow](UP_RISE.md) describes the earlier signed APK and provider evaluation. For a laptop-only rehearsal, run `python -m scripts.presentation_rehearsal --workspace <private-presenter-directory> --port 5198 --commit <checked-out-revision>` and open `http://127.0.0.1:5198/presentation/#desk`. Use the private gate and the same PIN. The local service operates on its own persistent rehearsal data.
