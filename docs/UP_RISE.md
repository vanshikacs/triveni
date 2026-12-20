# UP RISE release • TRIVENI 1.1

A presenter can rehearse the shared workflow locally. As of 20 December 2026, public three-device acceptance is open. The existing Railway site returned HTTP 200 for the homepage and health check, and 404 for the release, readiness and community endpoints. Its published API omitted the community and live-feed routes. The Railway CLI reported Unauthorized. The public site's source commit is unknown. Production records were preserved.

## Release artifacts

| Artifact | Verified property |
|---|---|
| `release/TRIVENI-UP-RISE-1.1.apk` | Package `app.shecodes.triveni`, version 1.1, code 2, minimum Android 7, target API 35. Same signing certificate as the supplied APK. APK signature and zip alignment checked. SHA-256 `0b23832c7a5464bda136e847b9badde558bc5256d06f8cfdcdffdb59f8193c69`. |
| `release/UP-RISE-release.json` | Full source revision, frontend entry hash, APK hash and verification status. |
| `release/TRIVENI-UP-RISE-source.bundle` | Release branch based on `0705cb3122fb61962491263bd69668f9a240a1ca`. Import into a repository containing that base. |
| Presenter files | On the presenter laptop, open `%TEMP%\triveni-up-rise-presenter\presenter-accounts.json` privately. Each participant receives only their own credential. `railway-private.json` in the same directory is for the staging service operator. Back up both in team-controlled secret storage before clearing temporary files. |

The APK opens an HTTPS site in a browser Custom Tab. The Android browser holds the site permissions and Web Push subscription. The browser fetches the live frontend from the selected server. Its default origin remains the existing Railway site. Select **Presentation server** at launch to save the assigned staging origin on each phone. Never use the default for the presentation until its release check passes. The original APK and its signer are preserved. [Custom Tabs](https://developer.chrome.com/docs/android/custom-tabs)

## Staging handover

1. Sign in to the existing Railway team and identify the authorized staging **project, environment and service**. Give that service one replica, a separate persistent volume mounted at `/data`, and a generated Railway HTTPS domain. Use the combined Docker service for both web and API. Leave `VITE_TRIVENI_API` unset so the frontend uses the same origin's `/api`.
2. In a clean checkout containing the base commit, run `git fetch PATH/TO/TRIVENI-UP-RISE-source.bundle refs/heads/release/up-rise-1.1:refs/heads/release/up-rise-1.1`, then `git switch release/up-rise-1.1`. Verify `git rev-parse HEAD` against the release manifest.
3. Import the individual values from the private Railway JSON into **that staging service's variables**. Set `ALLOWED_ORIGINS` to the exact HTTPS origin without a trailing slash. For a CLI upload set `TRIVENI_RELEASE_COMMIT` to the verified commit. A Git-connected deploy reads Railway's commit automatically. On the confirmed empty volume set `TRIVENI_INITIALIZE_EMPTY_VOLUME=1` for the first boot only. The boot guard rejects an existing unrelated volume. Remove the variable once the database exists.
4. Deploy the clean checkout using the selected service and environment. The paid hosted vision adapter is opt-in through server secrets and `TRIVENI_VISION_ENABLED=1`; the public-photo evaluation authorization covered only that evaluation. Enable hosted analysis of citizen submissions only when the team has approved that processing and provisioned working provider capacity. Offline BLIP is also available on a host with its model installed.
5. Run these commands from the presenter laptop. Replace the two values with the actual staging URL and release SHA. Registration verifies the remote revision before sending either citizen password. It creates the two presenter accounts and sets their locality. The preflight verifies HTTPS, frontend hash, release revision, database and media tables, four independent account credentials, locality, officer scope, foreground cursors and provider configuration. It closes its own sessions.

```powershell
$presenter = Join-Path $env:TEMP 'triveni-up-rise-presenter'
$origin = 'https://YOUR-STAGING-SERVICE.up.railway.app'
$commit = (Get-Content -Raw release/UP-RISE-release.json | ConvertFrom-Json).source_commit
.\.venv\Scripts\python.exe -m scripts.prepare_up_rise --workspace $presenter --register-origin $origin --commit $commit
.\.venv\Scripts\python.exe -m scripts.community_preflight --workspace $presenter --origin $origin --commit $commit
```

## Three-device acceptance sheet

| Device | Action | Record before signing off |
|---|---|---|
| All three | Open the same staging origin. Check `/api/release` on each. Install the APK on both phones. | Two handset models, Android/browser versions, network per device, shared commit and frontend hash. |
| Phone B | Sign in as `citizen_b`, open **Local civic activity**, confirm Lucknow, enable device notifications and grant site/browser notification permission. Put the app in the background and lock the phone. | Browser permission, saved device subscription, time locked. |
| Officer laptop | Open `/#desk`, use the roads officer credential, open the notification bell. | Scoped Lucknow roads desk. |
| Phone A | Sign in as `citizen_a` and enable device notifications. Open `/#report/photo`, capture a new public-infrastructure photo, choose its true location, describe what is visible, and invite local observations. Use an issue within the roads officer's actual scope. | Newly issued private TC reference, capture time, actual analysis state, model or fallback. |
| Phone B | Tap the OS notification on the lock screen. Inspect the LI issue and submit an observation. The officer must inspect and explicitly clear a safe photograph before B can view it. | OS arrival time, LI reference, contribution revision and acknowledgement. An in-app alert alone leaves the OS check open. |
| Officer laptop | Open the TC case from the bell. Inspect original photo, model observations or fallback, suggested routing and the community contribution. Review incident links and map, accept with a reason, then assign or update progress. | Officer action and assignment, linked incident, map placement and before/after desk statistics. |
| Phone A and Phone B | Lock A before acceptance. Tap A's actual OS update to open the private receipt. Sign in again if the browser opens a fresh tab. On B, reopen the LI issue and check its community-safe status. | A's OS arrival and private TC, B's updated status. Record separate results for foreground, background and locked delivery. |
| All three | Disconnect one device during an update, reconnect, refresh and reopen. Repeat across Wi-Fi and mobile data if available. | Same TC, LI, contribution, officer action and persisted timeline. |

**Database presentation.** In a separate private administrator session open **System health → Database overview**. Keep recent registrations and unrelated events folded. Enter only the new TC under **Trace receipt**. Show its pseudonymous owner, evidence ID and size, persisted photo assessment and model, routing and department, LI and contributor reference, scoped notices and device-job state, linked incident and status history. `provider_accepted` records the push service's acknowledgment. The physical phone supplies the separate evidence of visible delivery. A missing device job usually means no eligible account/device was enrolled when the event committed.

## Model results and continuity

The four public photographs were resized and stripped of metadata before processing. Each receipt used the same neutral text. No citizen uploads were used. Three OpenAI sample evaluations reached HTTP 429 after retries, and the fourth stopped at the circuit breaker. Zero hosted responses passed validation. TRIVENI retained the receipts and recorded the fallback. [Hosted evaluation](up-rise-vision.json)

| Photo | Local BLIP output from pixels | Routing result |
|---|---|---|
| Road damage | Described a person on a street, missed the pothole | Other, officer review |
| Garbage | Recognized a trash bin | Sanitation, presence of waste container only. Accumulation needs inspection. |
| Leaking pipe | Described the inside of a tube, missed the leak | Other, officer review |
| Unrelated apple | Recognized a green apple | Other, no department assigned |

The offline model generated four validated assessments. Two matched the expected category. A caption, deterministic jurisdiction routing and an officer decision are separate records or fields. The four examples are insufficient to estimate general accuracy. The default release image does not include the optional model weights. [Offline evaluation and image sources](up-rise-offline-vision.json)

For a local rehearsal with the installed model, run the following command. The server uses the existing persistent rehearsal database and private push settings. If a photo assessment fails, the receipt remains available for officer review. The in-app bell and recorded status history also remain available when device permission is denied or the push service is unreachable.

```powershell
$presenter = Join-Path $env:TEMP 'triveni-up-rise-presenter'
$snapshots = Join-Path $env:USERPROFILE '.cache\huggingface\hub\models--Salesforce--blip-image-captioning-base\snapshots'
$commit = (Get-Content -Raw release/UP-RISE-release.json | ConvertFrom-Json).source_commit
.\.venv\Scripts\python.exe -m scripts.community_demo --release --workspace $presenter --port 5197 --commit $commit --offline-model "$snapshots\c39c905a1ac68f0ee42ce3b85d8d983b16d884a7" --offline-config "$snapshots\82a37760796d32b1411fe092ab5d4e227313294b"
```

## Verification register

| Check | Result |
|---|---|
| Python regression | 73 tests passed, including the existing 72 and a new private owner push test. |
| Production build | TypeScript and Vite passed. Vite reported a large optional video chunk. Lint exited successfully with warnings. Release scan checked 93 public build files. |
| Eight browser suites | Community, pilot, geography, operations, WhatsApp lifecycle, consolidation, responsive and device recovery passed. WhatsApp used the test transport. |
| Three independent browser sessions | New report reached the desk in 273 ms and the locality inbox in 628 ms on this machine. Acceptance reached A in 257 ms. Offline catch-up and server restart passed. These are single local observations. |
| Signed app | Android 15 emulator installed v1.1, cold-launched the activity and reported version code 2. Device camera and physical lock-screen delivery remain open. |
| Push | Two disposable desktop Chrome profiles registered with the actual push service. A real application submission and officer acceptance drove the production sender and service worker. Chrome's notification API returned the expected LI route for B and private TC route for A. Recipient scoping, deduplication and logout also passed with a controlled sender. Android lock-screen appearance and tapping still require physical observation. |
| Physical or public staging acceptance | Awaiting Railway access, a dedicated staging service and two physical handsets. The existing public site runs an earlier API. |

The three launch criteria still requiring direct evidence are the pinned HTTPS staging build, acceptable real-photo analysis for the presentation cases, and a matching TC/LI with notifications seen on both physical phones. [Detailed application workflow](THREE_DEVICE.md)
