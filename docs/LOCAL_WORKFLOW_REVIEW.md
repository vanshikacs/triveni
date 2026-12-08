# Citizen-to-government workflow review

The [premium release review](PREMIUM_RELEASE_REVIEW.md) records the current intake, scoring policy, migration and acceptance results. The evidence below describes the preceding local checkpoint.

Local review, 8 December 2026. Open the [citizen portal](http://localhost:5173/) or [staff workspace](http://localhost:5173/#overview). The production build and API also run together on [port 8000](http://127.0.0.1:8000/). The guided jury links to a fictional department exercise inside the shared shell.

## Follow a receipt

1. Report a civic issue or accident in the citizen portal. The backend saves the original, issues the receipt and screens for immediate danger. Tracking shows reported observations, missing information, evidence coverage, possible links, department and human verification. Classification confidence is uncalibrated. The emergency call button opens 112.
2. Open the department inbox with a configured staff credential. An accident can generate an internal supporting-desk request. Each invited desk acknowledges its own request. Staff record field states and review uncertain classifications, duplicate links and independent faults. A state reviewer can split a missed civic report using distinct original excerpts and eligible local routes.
3. Open **Messages** for official progress, moderated community observations, the private receipt conversation or a consultation. Only supervisor-reviewed community text is shared across linked receipts. Official updates identify the posting desk. A supporting desk admitted to a consultation can post official updates. Private messages and private photos stay with their receipt.
4. Open **Map View** to filter active incidents by district, category, severity or search. Reports without coordinates remain available in the register. The incident panel identifies reported GPS accuracy, applicable SLA, current action and expected next step. The selected incident can show verified facilities, explicitly shared positions, straight-line distances and optional provider routes.
5. Submit fresh officer completion evidence. The citizen confirms or disputes the result. A verified repair moves to history and a dispute restores its active status. Verified contributions are visible in the private account after linking the receipt. Remote feedback can qualify on an emergency. Emergency scene evidence earns no points.
6. Use **Reports and Audit** for case history and inspection work. **Analytics** includes model evaluation and public performance. Scorecards compare like categories, severity and coordination complexity. Five incidents are required in a publication group. Missing feedback and undersized samples appear explicitly.

## Local acceptance

| Check | Observed result |
| --- | --- |
| Production browser build | TypeScript and Vite succeeded. The optional video SDK is a separate lazy-loaded bundle, about 431 kB gzipped. |
| Backend | 41 tests passed in disposable SQLite databases, including startup, restart, data retention, provider failures and authorization. |
| Accident journey | Separate mobile citizen and officer browser sessions completed intake, messaging, evidence, confirmation, active-map removal and historical lookup. HTTP tests additionally checked both department queues, notification delivery, consent-scoped resources, reviewed feedback, account rank and reopening. |
| Other browser checks | Civic repair and recognition, offline recovery, safe retries, the fictional walkthrough, nine fictional exercise views, device geolocation, simulated speech input, consultation and widths from 320 to 1440 px passed. |
| Database | The existing local store reached schema version 8. SQLite quick check returned OK and foreign-key check returned zero violations. The release startup test preserved a case and an unrelated database record across a restart. |
| Railway | A read-only request to the existing public health path returned HTTP 200 with HTML. The local endpoint returned health JSON. The release startup test used an existing temporary volume and an assigned PORT. The remote deployment and volume still require review before release. |

The deterministic engine classified 30/30 regression reports and 20/20 previously held-out reports. It detected 7/7 and 8/8 emergencies respectively. The frozen browser baseline classified 12/30 and 6/20 and detected 1/7 and 0/8 emergencies. The backend abstained from five regression routes and two held-out routes. Every department it did propose in those sets matched an expected desk.

Additional synthetic checks identified two missed independent splits and one missed integrity flag. Automatic splitting found one of three positive cases. The integrity screen flagged two of three positive cases. Neither screen flagged a negative case among its three negative examples. Staff can review the underlying text and repair missed splits. Integrity flags require human adjudication. The benchmark uses the existing evaluation data and does not measure accuracy on live citizens. Per-class and per-department matrices, duplicate-pair counts, false negatives, latency and cost are in the [evaluation output](product-engine-evaluation.json).

## Reproduce on Windows

Run these from the repository root with the project dependencies installed. The browser tests create temporary stores. The benchmark uses synthetic observations and makes no inference API calls by default.

```powershell
npm.cmd run build
npm.cmd run lint
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests
$env:TRIVENI_TEST_BROWSER = 'msedge'
.\.venv\Scripts\python.exe tests/e2e_accident.py
.\.venv\Scripts\python.exe tests/e2e_operations.py
.\.venv\Scripts\python.exe tests/e2e_responsive.py
.\.venv\Scripts\python.exe -m scripts.evaluate_phase2 --output docs/product-engine-evaluation.json
```

## Integration settings

| Capability | Server configuration and tested behavior |
| --- | --- |
| Structured LLM assessment | Set `TRIVENI_LLM_API_KEY` and the provider, base URL and model settings in the environment template. The local review had no model credential. Deterministic safety and the labelled review fallback ran. A live benchmark needs the `--live` flag. |
| Telephone, WhatsApp and audio | Configure the signed Twilio callback or the signed Meta webhook and registered phone number, as appropriate. Server transcription uses `TRIVENI_STT_API_KEY`. The isolated channel exercises and adapter tests use fictional inputs. |
| Audio/video room | Live media requires `AGORA_APP_ID` and `AGORA_APP_CERTIFICATE`. Room membership and case messages persist independently of media availability. |
| Facilities and routing | `TRIVENI_RESOURCE_DIRECTORY` names the maintained facility file. Entries need coordinates, uncertainty, source URL, LGD location, kind, name and current verification expiry. `TRIVENI_MAP_ROUTE_URL` supplies navigation links. `TRIVENI_ROAD_ROUTER_URL` selects an approved HTTPS OSRM-compatible provider. Staff choose whether to share a facility and incident coordinate pair. Distance and estimated drive time come from a validated provider response. The route adapter was tested against a controlled response. |
| Email | With no SMTP host, the local outbox records sandbox delivery. With test SMTP, set `TRIVENI_SMTP_SANDBOX_TO`. Actual government addresses require explicit approval, `TRIVENI_GOV_EMAIL_AUTHORIZED=1` and the maintained `TRIVENI_APPROVED_DESK_EMAILS` mapping. SMTP acceptance, confirmed delivery or bounce, and human acknowledgement have separate records. |
| Receipt confirmation | A trusted mail adapter with `TRIVENI_DELIVERY_WEBHOOK_SECRET` can POST `notification_id`, `case_id` and outcome `delivered` or `bounced` to `/api/officer/notifications/delivery-confirmation`. Send Unix seconds in `X-Delivery-Time` and a hex HMAC-SHA256 in `X-Delivery-Signature` over the timestamp, a period and the exact request bytes. Confirmations expire after five minutes and repeated confirmations are idempotent. |
| Recognition | `TRIVENI_POINTS_VERIFIED_REPORT`, `TRIVENI_POINTS_REVIEWED_EVIDENCE` and `TRIVENI_POINTS_HELPFUL_FEEDBACK` control demonstration points. Account standings count each qualifying activity once per incident. Public recognition is opt-in. |
| Release | Railway uses `python -m server.serve` and `PORT`. Production needs the existing SQLite file in `TRIVENI_DATA_DB` inside the attached persistent volume. [Deployment and rollback](DEPLOYMENT.md) covers the release procedure. |

The canonical receipt, case events, audit log and incident ID connect these features. Approved feedback examples contain structured categories and outcomes. Private narratives, exact coordinates and citizen identities are excluded. Incoming complaints do not trigger model training.

## Consolidated experience

The citizen and staff sidebars each have eight destinations. Receipt links carry the case ID into tracking, the map and private messages. Selecting an incident shared by several receipts asks the participant to choose the conversation. On phones, Messages opens the list first and provides a back link from the thread. External map tiles load after consent.

The profile supports a chosen name, private photo or avatar, district and locality, language, accessibility, in-app badges and reversible ranking consent. Citizen rankings include eligible private participants in the denominator and publish only opted-in names. Department scorecards require five comparable civic incidents, five rated outcomes, five assessable deadlines and five submitted repairs for a score. Ranks compare multiple scored peers within the same workload band, category, severity and coordination complexity. A confirmed repair can qualify for credit, and reopening it removes eligibility until verification.

Migration 008 adds tables for preferences, private photos, message attachments, send receipts and technical support reports. It runs against the existing SQLite path at startup. Reviewer access to submitted technical problems is under **Performance and Analytics → System health**.

Run these regression checks after building the frontend. They use disposable SQLite databases.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py'
$env:TRIVENI_TEST_BROWSER='msedge'
.\.venv\Scripts\python.exe tests/e2e_consolidation.py
.\.venv\Scripts\python.exe tests/e2e_accident.py
.\.venv\Scripts\python.exe tests/e2e_operations.py
```
