# TRIVENI AI integration release

9 December 2026 · Team SheCodes · Local release candidate

Open the [jury incident map](http://localhost:5174/#locations). In its header, **Demo environment → Water desk** opens the rural water officer’s assigned case without entering a credential. The [regular staff sign-in](http://localhost:5173/#desk) uses the team’s private server configuration. The two environments have separate records.

## What changed

| Area | Implementation |
|---|---|
| Citizen intake | One home reporting action leads to text, speech, audio upload, photos and location. The preview preserves the original text, extracts reported duration, identifies relevant missing information and allows up to three optional clarifications in English, Hindi, Hinglish, Awadhi or Bhojpuri. A citizen can edit, skip or confirm. Preview requests are bounded, cancellable and cached. Registration, analysis failures and later corrections share the receipt and audit log. |
| Department work | A primary incident can have separate required supporting tasks, owners, review deadlines and completion records. A pending required task blocks closure. A supervisor can record a reasoned exception. Split and merged reports retain their original receipts. |
| Geographic intelligence | Both roles use the same Incidents, Heatmap and Departments layers. The heatmap supports distinct incidents, complaint volume and severity weighting. An incident can show multiple recorded desk responsibilities and straight-line office distances. Completed work leaves active layers and reopening restores it. |
| Location privacy | Citizens see exact locations for their own receipts. Public routine civic reports are grouped into approximate cells with at least three distinct incidents. Each assignment line requires an exact department and LGD area match. Staff views enforce their casework scope. Office discovery also works in areas with no incidents. Jury facilities are labelled fictional. |
| Notifications and PDF | Citizen and staff bells show linked, durable events, unread counts and read controls. Desk acknowledgment is independent of delivery. A background job issues due and overdue review notices. Assignments generate immutable, versioned snapshots and PDF files. Staff can view or download a full brief. Email carries a minimized attachment. Mukta’s Latin and Devanagari fonts are embedded and shaped locally. |
| WhatsApp | The signed Twilio adapter uses the existing JanVaani conversation, case intake and audit trail. It supports confirmation, clarification, sender-owned status lookup, opt-in, opt-out, media and location. Inbound jobs and outbound state survive a restart. The existing telephone and Meta integrations retain their endpoints. |
| Recognition and oversight | The All tab shows leaders within comparable category cohorts, with sample size. Category rankings, reviewed contribution scoring, reopening adjustments and quarterly inspection records use database events. Supervisors can export the selected quarter’s referral records as CSV. |
| Simplification | The large exercise banner became a compact role menu. Home’s duplicate reporting entry points became one CTA. Citizen and staff navigation use the same shell. The accessible incident list and private-receipt location details remain available when tiles fail. |

The department identifiers and review targets are demonstration policies. The source data validated as 15 LGD entities, 14 internal desks, 150 synthetic multilingual grievances and 30 held-out evaluation reports. The existing independent assessment contains another 20 synthetic reports. The new jury map uses 14 fictional incidents generated through ordinary casework in an isolated database. [LGD subset and provenance](../data/lgd_up.json) · [Routing directory](../data/department_directory.json)

The web map uses ordinary attributed viewport tile requests. Manual pins and the existing LGD directory supply location input. The portal offers a direct call to 112 and links to the UP grievance service. [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) · [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) · [Emergency Response Support System](https://112.gov.in/) · [Jansunwai](https://jansunwai.up.nic.in/)

## AI and provider evidence

The server supports OpenAI-compatible JSON extraction and native Anthropic Messages. The regular environment supplied an OpenAI credential for `gpt-4o-mini`. The external availability check returned **HTTP 429** after two bounded attempts. The benchmark stopped live scoring at that point. The jury environment used the deterministic safety, classification and directory retrieval path. A successfully billed model call, model accuracy and live-model cost are unmeasured. No training or large model download was involved.

| Frozen synthetic split | Category correct | Emergency recall | False alarms | Correct routes / issued | Abstained | In-process median / P95 |
|---|---:|---:|---:|---:|---:|---:|
| 30 regression, archived browser | 12/30 | 1/7 | 1 | 9/14 | 16 | 0.20 / 0.92 ms |
| 30 regression, backend rules | 30/30 | 7/7 | 0 | 25/25 | 5 | 1.66 / 2.42 ms |
| 20 independent, archived browser | 6/20 | 0/8 | 2 | 5/5 | 15 | 0.27 / 1.72 ms |
| 20 independent, backend rules | 20/20 | 8/8 | 0 | 18/18 | 2 | 1.47 / 1.68 ms |

Rule-based inference incurred zero external API cost. The browser missed expressions for collapse, breathing difficulty, entrapment, active fire, assault and electrical shock. The backend had zero missed labelled emergencies in these sets. On separate six-example checks the rules missed one multi-issue split and one integrity signal. A trained officer can review both. Three positive duplicate pairs existed in the regression set and none in the independent set. These are small, synthetic local measurements. [Raw output and input hashes](product-engine-evaluation.json) · [Case-by-case emergency analysis](AI_EVALUATION.md)

## Geographic intelligence upgrade checks

The production build and all 49 backend tests passed. The browser checks used the compiled application, temporary SQLite casework, Microsoft Edge and a Pixel 7 touch profile. The map suite served test tiles locally and also exercised failures and recovery. Android coverage used emulation.

| Area | Observed result |
|---|---|
| Visibility and lifecycle | Anonymous visitors received approximate civic cells. A receipt opened its owner’s pin. A foreign receipt and an unrelated desk could not retrieve that pin. Submitting a repair removed it from active results. A reopened repair returned. |
| Incident selection | Five distinct incidents produced a cluster of five. The six linked complaints remained separately counted. Zoom separated markers. Computed marker colours matched all four severity bands. A collision displayed primary police and supporting hospital markers with two measured lines. |
| Heatmap | The coordinate-based canvas changed with intensity, radius, threshold and complaint volume. Opacity changed the displayed layer. Category and custom date filters changed the results. Hotspot selection preserved the Leaflet instance. |
| Office discovery | Search, category selection, marker selection, nearest sorting, manual pins, granted GPS and denied GPS were exercised. The regular localhost directory opened the SGPGIMS listing with its sourced contact and destination coordinates. Exercise offices displayed their fictional status. |
| Map resilience and mobile | During a tile failure, the receipt, list and distance remained accessible. Retrying restored tiles, attribution and zoom. The bottom drawer and office selection worked in the touch browser. |
| Localhost demonstration | The citizen water receipt displayed 1.6 km to its fictional Harpalpur office. The supervisor map showed 14 distinct Lucknow incidents in the exercise database. |

Reproduce with `npm run build`, `python -m unittest discover -s tests` and `python tests/e2e_geography.py`. [Geography browser checks](../tests/e2e_geography.py) · [Backend casework checks](../tests/test_final_workflow.py)

## Earlier integration release checks

All 47 backend tests and 12 browser suites passed. The release gate used the actual FastAPI application, temporary SQLite databases, the compiled frontend and headless Microsoft Edge. Public map screenshots use the jury database and real attributed OSM tiles. The isolated browser checks also exercised unavailable tiles. The 27 checked server runtime dependency versions were compatible. A full pip check of this system-inheriting development environment also reports an unrelated Streamlit installation requiring an older Pillow. The deployment requirements omit Streamlit. The regular local database migrated to version 11, retained its 16 cases, passed SQLite quick-check and had zero foreign-key violations.

| # | Scenario | Result | Observation |
|---:|---|---|---|
| 1 | Hindi intake | Passed | Private preview, linked registration and route |
| 2 | Hinglish intake | Passed | Water report and multi-asset example |
| 3 | Awadhi intake | Passed | Original text, category and desk |
| 4 | Bhojpuri intake | Passed | Registration through repair, closure and appeal |
| 5 | English intake | Passed | Case, desk and receipt |
| 6 | Voice recording and transcription | Passed in simulation only | Browser speech input was simulated. Recorded/uploaded audio, provider-unavailable state and text recovery were exercised. Live STT needs configuration. |
| 7 | Contextual follow-up | Passed | A leak prompts a supply question. The answer changes the next assessment and survives registration. Live LLM quality is unmeasured. |
| 8 | Confirm and register | Passed | Preview stays private. Replay returns one receipt. |
| 9 | Multi-department routing | Passed | Separate tasks, supporting acknowledgment and required-work closure gate |
| 10 | Related reports | Passed | Evidence-backed proposals and authorized merging |
| 11 | Nearby distinct reports | Passed | Asset and landmark differences preserve separate incidents |
| 12 | Emergency | Passed | Safety floor, human review, direct 112 and 15/15 labelled emergencies |
| 13 | Incorrect routing | Passed | Staff correction preserves original decision and audit |
| 14 | Active incident map | Passed | Scoped case records, counted markers and selected incident |
| 15 | Filtered heatmap | Passed | Nonempty density canvas, density measure and filter suppression |
| 16 | Closure leaves active map | Passed | Confirmed closure reduces active count and preserves history |
| 17 | Reopen restores map | Passed | Dispute restores active incident and group count |
| 18 | Staff acknowledgment | Passed | Authorized desk acknowledgment persists |
| 19 | Citizen–department messages | Passed | Two independent browser sessions exchanged official and private messages |
| 20 | Audio messages and spoken status | Passed | Private audio transfer, real English/Hindi exercise WAVs, browser playback and matching transcript |
| 21 | Citizen notifications | Passed | Receipt ownership, unread count and persistent read cursor |
| 22 | SLA reminders | Passed | Overdue notice reached desk and citizen. Two scheduler runs produced one reminder. |
| 23 | PDF | Passed | Actual authorized browser download, PDF signature, immutable older version and minimized MIME attachment |
| 24 | Live authorized email | Requires external configuration | Local SMTP fixture accepted the attachment. Live SMTP host and test inbox are absent. |
| 25 | Twilio inbound | Passed in simulation only | Signed requests entered the real webhook and confirmed a durable case. Live sender is unconfigured. |
| 26 | Authorized outbound WhatsApp | Requires external configuration | Mock Twilio transport received the form and verified callbacks advanced its status. No handset receipt was available. |
| 27 | Webhook replay | Passed | Repeated MessageSid produced one reply and one intake |
| 28 | Signature rejection | Passed | Unsigned request rejected before queueing |
| 29 | Feedback and reopening | Passed | Verified repair, dispute, preserved history |
| 30 | Jan Samman recalculation | Passed | Verified points increased, reopened repair reversed the credit |
| 31 | Department category leaderboard | Passed | Four actual category cohorts with comparable rows |
| 32 | All category leaderboard | Passed | Browser champion count matched the public performance API |
| 33 | Quarterly root cause | Passed | Recurrence referral, scoped assignment and recorded officer findings |
| 34 | AI timeout and fallback | Passed in simulation only | Timeout fixture exercised bounded retry. The real service separately returned HTTP 429. |
| 35 | Restart persistence | Passed | Combined process restarted against the same database and recovered its receipt |
| 36 | Staff authorization | Passed | Citizen credentials rejected for staff actions, another desk’s brief and private records |
| 37 | Android layout | Passed | Touch/browser emulation, phone map, mobile messages, PWA checks and viewport widths 320–1440 px. Physical handset testing is outstanding. |
| 38 | Build and Railway-compatible startup | Passed | Production frontend compiled. Combined process and persistence guard ran locally. Hosted redeployment remains pending. |

[Backend workflow assertions](../tests/test_final_workflow.py) · [Map browser check](../tests/e2e_geography.py) · [Jury browser check](../tests/e2e_jury_release.py) · [Restart check](../tests/test_serve.py)

## External channel setup

**Twilio WhatsApp.** In the server environment set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM` (the authorized `whatsapp:+E164` sender), a stable random `TRIVENI_CHANNEL_SECRET` of at least 32 characters, `PUBLIC_BASE_URL` (the exact public HTTPS origin) and `TRIVENI_WHATSAPP_MODE=sandbox` or `production`. Set the sender’s **When a message comes in** webhook to HTTP POST at `<PUBLIC_BASE_URL>/api/janvaani/twilio/inbound`. Each outbound request supplies its own signed-callback URL at `/api/janvaani/twilio/delivery?job=…&ref=…`. Keep the query intact behind the proxy. Check the mode at `/api/janvaani/twilio/status`. The sandbox recipient must join the authorized sender.

Send a text, reply `DETAIL` followed by a clarification, then `YES`. Use `STATUS` for the current case or `STATUS TC-…` for a receipt created by that sender. `UPDATES ON` enables case notices and `STOP` disables them. Free-form messages require an open 24-hour service window. Outside the window, configure approved `TWILIO_WHATSAPP_UPDATE_TEMPLATE_SID` and `TWILIO_WHATSAPP_REMINDER_TEMPLATE_SID` values whose first parameter accepts the case reference. An unavailable template or uncertain delivery remains recorded. This installation lacks the WhatsApp sender. [Twilio WhatsApp guidance](https://www.twilio.com/docs/whatsapp/key-concepts) · [Webhook validation](https://www.twilio.com/docs/usage/webhooks/webhooks-security)

**Mail and speech.** Configure `TRIVENI_SMTP_HOST`, `TRIVENI_SMTP_PORT`, `TRIVENI_SMTP_FROM`, optional SMTP authentication, `TRIVENI_PUBLIC_ORIGIN` and `TRIVENI_SMTP_SANDBOX_TO` for an authorized inbox. Keep government addressing disabled for the demo. Signed delivery confirmations require `TRIVENI_DELIVERY_WEBHOOK_SECRET`. SMTP acceptance, a delivery receipt and an officer acknowledgment have separate states. Real speech transcription requires `TRIVENI_STT_API_KEY`. Hosted synthesis requires `TRIVENI_TTS_API_KEY` and a tested language/voice configuration. The jury launcher can synthesize English and Hindi locally with eSpeak NG. Dialect text intake is tested and independent of provider speech coverage. [Server settings](../.env.example)

## Local startup and verification

From the repository root in PowerShell, use the existing private `.env` and database path.

```powershell
npm.cmd ci
npm.cmd run build
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server/requirements.txt -c server/constraints-tested.txt
.\.venv\Scripts\python.exe -m server.datasets --check
.\.venv\Scripts\python.exe -m uvicorn server.main:app --env-file .env --host 127.0.0.1 --port 8000 --no-access-log
```

In a second terminal run the built frontend at port 5173. It proxies API requests to port 8000.

```powershell
npm.cmd run preview -- --host 127.0.0.1 --port 5173 --strictPort
```

In a third terminal start the isolated jury environment and use the printed local address.

```powershell
.\.venv\Scripts\python.exe -m pip install espeakng-loader==0.2.4
.\.venv\Scripts\python.exe -m scripts.jury_showcase
```

Reproduce the checks with the existing test dependencies and Microsoft Edge installed.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
.\.venv\Scripts\python.exe -m scripts.evaluate_phase2 --live --output docs/product-engine-evaluation.json
$env:TRIVENI_TEST_BROWSER="msedge"
.\.venv\Scripts\python.exe tests/e2e_accident.py
.\.venv\Scripts\python.exe tests/e2e_jury_release.py
.\.venv\Scripts\python.exe tests/e2e_geography.py
```

## Railway, pilot and jury

To redeploy after authorization, identify the existing Railway service, attached volume and exact SQLite file. Make and verify a SQLite-consistent backup. Record case, incident and audit counts. Set `TRIVENI_DATA_DB` to that file under the volume mount. Use the repository Dockerfile and its `python -m server.serve` entrypoint. Remove a static-only start override if present. After release, check JSON at `/api/health`, a scoped receipt and the original counts before accepting submissions. Keep the previous release and backup for rollback. For custom tiles, provide the approved `VITE_OSM_TILE_URL` at frontend build time. [Deployment and rollback](../DEPLOYMENT.md)

A district pilot needs verified desk contacts and locations, tested device speech, authorized live channel delivery, operational access controls, an accessibility trial and a prospective multilingual safety review. Set explicit incident-response ownership and retention rules before handling real public traffic. Expansion beyond one local process needs a spatial database, dedicated job workers, managed media storage, contracted tile capacity and measured recovery/load targets. The recorded local checks do not establish statewide capacity. [Prior local load measurements](jury-capacity.json)

**Jury sequence.** Submit a regional-language report, answer its contextual question and open the receipt. Switch to the water desk, acknowledge the case, download its PDF and post a field update. Confirm a repair as the citizen, then reopen it. Show active/history on the map, the category champions and the associated audit events. The recording guide includes seeded shortcuts for a four-minute presentation. [Jury guide](../JURY_DEMO.md) · [Incident map](screenshots/geography-incidents.png) · [Density map](screenshots/geography-heatmap.png) · [Department locations](screenshots/geography-departments.png)

