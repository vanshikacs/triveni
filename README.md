# TRIVENI AI · Team SheCodes

See the [production verification and protected officer presentation guide](docs/PRODUCTION_ACCEPTANCE.md) for PR #8's live status, tenant activation and two-phone sign-off.

For the v1.1 Android build, shared staging setup, live photo evaluation and device acceptance, see the [UP RISE presenter guide](docs/UP_RISE.md).

For the current integrated build, start with the [pilot walkthrough and readiness matrix](docs/PILOT.md), [local acceptance results](docs/PILOT_TESTS.md) and [HTTP reference](docs/PILOT_API.md).

## Five jury cases

Open **Home → Five jury cases**, then choose **Citizen receipt** or **Staff case**. The five fictional incidents cover a water repair shared by 12 receipts, an Awadhi electrical hazard, a Bhojpuri road complaint with photo evidence, a verified sanitation repair and a police–medical accident. [Local jury workspace](http://localhost:5188/#home) · [Railway jury entrance](https://triveni-production.up.railway.app/jury-workspace/) · [Case IDs and recording guide](JURY_DEMO.md)

If the Railway entrance returns 404, check the public health response for `jury_available`. A value of `false` means the running service needs a `TRIVENI_JURY_ACCESS_TOKEN` of at least 32 characters in its environment. Apply the service variable and deploy the change. Sign in at the jury entrance with username `jury` and that token. Startup seeds a separate fictional workspace. [Health check](https://triveni-production.up.railway.app/api/health) · [Setup instructions](JURY_DEMO.md#release-and-initialize)


[9 December integration report and 38 release checks](docs/INTEGRATION_RELEASE.md) · [Open the citizen incident and department map](http://localhost:5174/#locations)

## Open TRIVENI AI

Use the citizen portal to report an issue, follow a receipt, open its map, or exchange messages. Staff sign in to the department overview using the same shell. The guided jury includes a clearly labelled fictional incident workspace. [Citizen portal](http://localhost:5173/#home) · [Department overview](http://localhost:5173/#overview) · [Guided jury](http://localhost:5173/#jury)

Private text, photos, audio replies and authorized voice/video sessions are available under **Chat / JanVaani** for citizens and **Messages** for staff. **Assigned Incidents** includes casework and officer corrections. **Performance and Analytics** includes quarterly inspections, AI evaluation and state-level analysis. **Reports and Audit** includes the scoped incident register and audit history.

### Incident Map

Citizens and staff share **Incidents**, **Heatmap** and **Departments**. Citizens can select a receipt or browse approximate civic areas. A public area needs three distinct routine incidents after filtering. Staff see incidents within their casework permissions. Submitted repairs move to history while awaiting confirmation. Reopening restores them to the active view.

On the staff **Overview**, select a map incident to see its operational timeline. **Open full incident map** carries that case into the dedicated map. The department directory is also available to desks with an empty incident queue.

Select an incident to see the listed offices of its primary and acknowledged supporting desks. Each distance is measured from the reported pin to an office for that desk in the same LGD area. An office listed in discovery can be nearby without having a case assignment. For discovery, choose a map pin or allow **My location** to sort the list. Fictional offices carry exercise labels. The bundled public directory starts with the SGPGIMS patient registration location in Lucknow. [Office source and contact provenance](data/public_offices.json)

The heatmap uses distinct incidents, linked complaint volume or severity weights. Sliders affect the display. Hotspot counts, lifecycle and dates come from the case database. Staff can open the existing quarterly inspections view from the hotspot panel. Dates follow the Uttar Pradesh calendar.

The map requests attributed tiles for the current viewport. Public OSM tiles have best-effort availability. Configure an appropriate tile service with `VITE_OSM_TILE_URL` for larger deployments. The list, office details and distances also work when tiles are unavailable. [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/)

Run `python tests/e2e_geography.py` after building the frontend to exercise both map roles against a temporary database. Set `TRIVENI_TEST_BROWSER` to the installed Playwright browser channel if needed. Browser checks intercept tile requests locally.

Run the combined application locally on port 8000. The homepage opens citizen intake, private complaint tracking, Jan Samman and the guided jury exercises. Officers sign in using their assigned private credential. The [deployment guide](DEPLOYMENT.md) contains the build, seed, start and backup commands.

| Release guide | Contents |
|---|---|
| [Feature completion](FEATURE_COMPLETION.md) | Six modules, verified workflows, limitations and the legacy approval boundary |
| [Architecture](ARCHITECTURE.md) | Case ownership, safety, routing, evidence, rooms, persistence and cost |
| [AI evaluation](AI_EVALUATION.md) | Endpoint results, multilingual errors, latency and reproducibility |
| [Security](SECURITY.md) | Roles, private receipts, cryptographic boundaries and deployment controls |
| [Jury guide](JURY_DEMO.md) | Four-minute recording, populated fictional rankings and local Hindi/English speech |

**Every voice matters. Every incident finds its way.**

Idea-stage prototype for the AI Kaushal Hackathon 2026 (use case: *Universal Intake, Triage & Routing Engine*, CM Office / IT & Electronics Department, Government of Uttar Pradesh). Team: Vanshika Saxena (lead), Samridhhi Tripathi, Sumaiya Khan.

It demonstrates one idea: **many fragmented citizen complaints → one proposed incident that an officer confirms.**

> **SIMULATED DEMONSTRATION DATA — NOT LIVE GOVERNMENT RECORDS.**
> The sample catalog and walkthrough contain synthetic reports. Citizen submissions and staff decisions in the Phase 2 workflow are persisted in the backend. Department mappings and SLAs are demonstration policies. Only a caller using 112 can initiate an official emergency call through this interface.

## Run the operational MVP

The [jury release report](docs/JURY_RELEASE_REVIEW.md) includes the screenshot comparison, current regression counts, evaluation limits and deployment status. Open the [populated jury workspace](http://localhost:5174/#samman) after starting the [recording launcher](JURY_DEMO.md).

The [premium release review](docs/PREMIUM_RELEASE_REVIEW.md) records the regional intake, rankings, regression results and Railway release decision. The [local workflow review](docs/LOCAL_WORKFLOW_REVIEW.md) covers the citizen-to-department journey, acceptance results, evaluation misses and integration settings.

The [final QA report](docs/QA_REPORT.md) records the tested build, failure recovery and capacity measurements. The [feature matrix](docs/FEATURE_AUDIT.md), [deployment and rollback guide](docs/DEPLOYMENT.md) and [hackathon demonstration](docs/DEMO_SCRIPT.md) cover release and presentation.

Use an isolated hackathon instance with synthetic reports. The citizen portal, department workspace and state dashboard use the same FastAPI service and persistent SQLite database. On a new checkout, activate a Python 3.11+ virtual environment and run the following from the project root.

```sh
npm ci
npm run build
python -m pip install -r server/requirements.txt
python scripts/configure_demo.py
python -m server.datasets
python -m server.demo
python -m uvicorn server.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Open [TRIVENI on localhost](http://localhost:8000/). The setup creates private credentials in the ignored server `.env`. The water team token in `TRIVENI_DESK_ACCOUNTS` opens its department inbox. `TRIVENI_OFFICER_TOKEN` opens central triage and `TRIVENI_REVIEWER_TOKEN` opens state oversight. Copy the appropriate token into the corresponding staff sign-in field. Staff tokens stay in page memory and are cleared on sign-out.

| Experience | What to try |
|---|---|
| Citizen reporting · `#report` | Hindi or English UI, text or dictation, consent-based GPS, optional photo and a private receipt |
| My complaints · `#history` | Save or import a private receipt, see messages, review completion evidence, confirm, dispute and control recognition consent |
| Department · `#desk` | Search scoped incidents, assign responsibility, transfer, request clarification, interpret, submit evidence and coordinate repair |
| Central review · `#command` | Compare original and corrected recommendations, confirm or reject a link, retry inference and approve reviewed examples |
| State oversight · `#state` | Inspect database counts, review performance, search/export audit events and administer versioned routing changes |

Set `OPENAI_API_KEY` for the default provider or configure an alternative server-side provider in `.env.example`. Without credentials each durable receipt shows limited rules fallback and goes to review. The synthetic 12+1 seed reuses the existing corpus. Running it again preserves completed work. Existing operational deployments apply the additive schema at startup.

Use the [four-minute demo](DEMO_SCRIPT.md), [feature inventory, upstream review and deployment notes](docs/operations.md), [measured MVP evaluation](docs/mvp-evaluation.json) and [case-by-case safety audit](docs/phase2.md).

## Frontend development and fictional walkthrough

The frontend uses Node 20+. Phase 2 intake requires Python 3.11+ and FastAPI. The dataset catalog and fictional walkthrough also work on a static host.

```bash
npm install
npm run dev          # http://localhost:5173
```

Production build (static files in `dist/`, relative paths, works from any static host or sub-folder):

```bash
npm run build
npm run preview      # http://localhost:4173
```

### Reference and grievance datasets

Open **Sample cases** (`#samples`) to browse 150 synthetic reports, inspect expected routes, and follow duplicate incidents and officer corrections. The static site loads the sample files on demand. When `VITE_TRIVENI_API` is set, this screen reads the seeded database through `GET /api/datasets/demo`.

| File | Contents |
|---|---|
| [LGD subset](data/lgd_up.json) | 15 official entries for Uttar Pradesh, its demo districts, and selected blocks, subdistrict, local bodies and villages. Each entry points to the source URL, request parameters and selected government fields. |
| [Department directory](data/department_directory.json) | 14 internal routing desks across 13 categories, supported LGD jurisdictions, escalation roles and assumed first-review SLAs. |
| [Demo grievances](data/grievances.jsonl) | 30 original reports each in Hindi, Hinglish, English, Awadhi and Bhojpuri. The reports use invented events, landmarks and times. There are no citizen names, contact details, GPS points or attachments. |
| [Held-out evaluation](data/evaluation.jsonl) | 30 additional reports, six per language, with independent incident IDs. Only the offline evaluation tools and seed database consume this split. |

The LGD snapshot was retrieved on **8 December 2026**. Its village records retain both the revenue subdistrict and block/panchayat relationships. The two fictional Lucknow ward labels from the walkthrough have null LGD codes and require verification. The dialect labels are author-assigned and await independent linguistic review. [Official Local Government Directory](https://lgdirectory.gov.in/)

From the repository root, the offline seed requires only Python 3.9+ and its built-in SQLite library.

```bash
python -m server.datasets --check
python -m server.datasets
python -m unittest discover -s tests -p test_datasets.py
```

The default database is `server/triveni-fixtures.sqlite3`. For a different location, set `TRIVENI_DATA_DB` in both the seed process and the backend. The seed also accepts `--db PATH`. Reruns replace only the fixture tables inside a single transaction. To review a fresh source snapshot separately, use `python scripts/refresh_lgd.py --output lgd-candidate.json`. Routine seeding and deployment use the checked-in snapshot offline.

Each JSONL line contains report inputs, an `expected` annotation and an ordered list of synthetic `scenario_events`. A shared `incident_id` identifies a duplicate group. `distinct_from` records a similar but separate incident. Empty department candidates mean abstention. The emergency label and the clarification question are independent, so a report with a missing location can still need immediate human review. Event sequences preserve the original suggestion, the correction and its reason.

| Cases | What to inspect |
|---|---|
| D-001 through D-013 | Twelve reports about one main at the blue gate. D-013 concerns the library branch and has a separate incident. |
| D-027 and D-059 | A provider timeout and malformed output after complaint persistence, followed by manual review. |
| D-095 and E-006 | An incorrect electricity routing decision and an officer transfer to the public lighting desk. |
| D-051 and D-124 | A reopened road repair and citizen confirmation of a successful lighting repair. |
| E-008 and E-018 | A routine fire drill with corrected urgency and a breathing emergency with a missing location. |

### Phase 2 intake and safety

The built site can run on one origin with the API. The runtime tables initialize in the existing SQLite database on startup. Existing datasets do not need rebuilding.

```bash
npm run build
python -m pip install -r server/requirements.txt
# On a new checkout, copy .env.example to .env. Configure two distinct random staff tokens.
# Set TRIVENI_SERVE_WEB=1 in .env for single-origin hosting.
python -m uvicorn server.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/#report** for intake and **http://127.0.0.1:8000/#command** for staff review. For Vite development, start the same backend and run `npm run dev`. The local environment prepared for this workspace has separate generated `TRIVENI_OFFICER_TOKEN` and `TRIVENI_REVIEWER_TOKEN` values in the ignored `.env`. On a new deployment, generate each value independently with `python -c "import secrets; print(secrets.token_urlsafe(36))"`.

Set `OPENAI_API_KEY` in the server environment for default model extraction. Without credentials every report still receives a durable ID, a safety screen and labelled fallback in the review queue. The implementation also supports other OpenAI-compatible endpoints and native Anthropic Messages. [Provider settings, workflow, audit and evaluation](docs/phase2.md)

### Reproduce the tests and benchmark

```bash
python -m unittest discover -s tests -p "test_*.py"
python -m scripts.evaluate_phase2
python -m scripts.evaluate_phase2 --live
npm run build
python -m pip install playwright
python -m playwright install chromium
python tests/e2e_phase2.py
```

The browser test starts a real temporary server with a private SQLite database and separate random staff credentials. Set `TRIVENI_TEST_BROWSER=msedge` to use an installed Edge browser. The live benchmark reads the server's model settings and submits only the two synthetic assessment sets. The checked-in run measured 7/7 regression and 8/8 blind emergencies with the backend rules. Live inference was unmeasured because credentials were absent. [Measured results and fingerprints](docs/phase2-results.json)

## Screenshots

`docs/screenshots/`: overview, report analysis, incident fusion, officer approval, command centre (taken from the tested production build).

## Application screens

| Route | Screen | What it proves |
|---|---|---|
| `#home` | Product entry | The idea in one visual: 7 reports from 3 villages converge into one proposed incident; a nearby unrelated report stays apart |
| `#samples` | Sample cases | Filter the synthetic corpus by language or scenario and inspect its LGD source, expected routing, incident group and case history |
| `#report` | Citizen intake | Persisted case receipt, immediate safety screen, backend analysis, same-case retry and 112 access |
| `#command` | Officer review | Durable queue, original and corrected decisions, department inboxes, audit and separately approved examples |
| `#desk`, `#history`, `#state` | Persisted workflows | Operational department work, citizen feedback and state oversight described above |
| `#walkthroughReport` | Fictional reporting walkthrough | Hindi/English UI, preloaded Hindi transformer complaint, sample complaints, location, optional photo, sample voice note and (in Chrome) live dictation; a five-step analysis that shows what each step found |
| `#intelligence-<caseId>` | Case intelligence + **Incident Fusion** | Structured case, highlighted evidence words, routing score against a review threshold, reasons, alternatives; reports threaded into one proposed incident with an evidence panel and "considered but not linked" reports |
| `#walkthroughCommand`, `#command-<incidentId>` | Officer command centre | KPIs, searchable/filterable incident table (Hindi search works), location panel, review queue, activity log, incident drawer: inspect, approve/reject merge, split, change department, approve routing, set status, add notes |

## Original walkthrough features

- Complaint submission and analysis in Hindi and English, with the five processing steps showing real results
- Preloaded Hindi transformer complaint and four sample complaints
- Location matching to the fictional gazetteer, including typos (for example "Sarai Devipr")
- Urgency rules: hazard words → P1; essential service down 2+ days or many households → P2
- Routing score with a review threshold of 0.75; low scores and ambiguous cases go to human review
- Incident Fusion: weighted similarity (issue type, shared terms, distance, time) proposes links; evidence panel; near misses shown with the reason they were excluded
- Officer actions: confirm merge, reject merge (reports become separate incidents), split one report out, change department, approve simulated routing, change status, add notes. Every action has a confirmation dialog, a toast and an activity-log entry
- Search across ID, village (Hindi or English), issue and complaint text; filters for status, priority and department; clickable KPIs
- State saved in `localStorage` and survives refresh; **Reset demo** restores the seed
- Responsive from 390 px phones to wide desktops; keyboard navigation (table rows, dialogs, Escape to close); visible focus; reduced-motion respected

## Original walkthrough scope

| Item | Status |
|---|---|
| "AI" in the default build | A deterministic, transparent rule pipeline (keywords, rules, small gazetteer, weighted similarity). Labelled "Demo rule pipeline" in the UI. **Not a trained model.** |
| LLM extraction | Optional backend, tested with a mock server; not tested against a live OpenAI key in this environment |
| Routing score | A heuristic, not a calibrated probability. The conformal calibration in the proposal is future work |
| Sample voice note | Types out a pre-written transcript. No audio is recorded or transcribed |
| Live dictation | Uses the browser's Web Speech API where available (Chrome); quality depends on the browser |
| Photo | Attached and shown as evidence; image understanding is not active |
| Location panel | Schematic placement from invented, approximate coordinates; no tile map or geocoding |
| Resolution-time estimates, spike detection, weekly brief | In the proposal; not in this prototype |
| Government dispatch and notifications | Simulated. The separate server workflow protects officer actions with staff credentials. |

## Tested demo workflow

`tests/e2e_demo.py` (Playwright; `pip install playwright && playwright install chromium`, then `python tests/e2e_demo.py http://localhost:4173/`) runs the exact demo against the production build: reset → submit the Hindi complaint → check the five steps → open intelligence → inspect a report → command centre → approve merge → approve routing → add note → set *In progress* → reload and confirm persistence → Hindi search → priority filter → review queue → change department and approve on the anganwadi case → activity log → split a report → reset. It passed with no console errors. Fallback and mock-LLM modes were also tested.

## Deploying

For the catalog and fictional walkthrough, static hosting is sufficient. For citizen intake and the staff queue, deploy the backend as well.

- **Netlify / Vercel / Cloudflare Pages:** build command `npm run build`, output directory `dist`.
- **GitHub Pages:** `npm run build`, then publish `dist/` (paths are relative, so a sub-path works).
- Backend: run FastAPI with a persistent volume for `TRIVENI_DATA_DB`, HTTPS and private staff credentials. For split hosting, set `ALLOWED_ORIGINS` to the frontend origin and rebuild Vite with `VITE_TRIVENI_API=https://<backend>/api`.

## Project structure

```
src/
  lib/types.ts        data model
  lib/seed.ts         simulated dataset (19 complaints, 8 incidents) and gazetteer
  lib/pipeline.ts     deterministic demo pipeline: language, concepts, urgency, location, routing, related reports, evidence
  lib/fusion.ts       recomputes fusion evidence for an incident
  lib/store.tsx       fictional walkthrough state and officer actions
  components/         UI kit, FusionBoard, LocalityPanel
  screens/            Entry, Report, Intelligence, Command
server/main.py        FastAPI service and optional single-origin static host
server/cases.py       durable intake, staff review, corrections and audit
server/intelligence.py multilingual rules, directory retrieval and incident candidates
server/model.py       validated provider adapters
```

Design: Martel (display) and Mukta (text), both with full Devanagari support; warm ivory surfaces, ink text, deep teal, restrained saffron. The mark is three streams meeting at one point: the confluence that gives TRIVENI its name.

## Citizen and department workspaces

The home screen opens the microphone, text entry or photo reporting. On phones the bottom bar links to Home, Report, Track, Samman and Profile. The Profile screen includes Android installation guidance. Use HTTPS on a device or localhost for service workers, GPS and microphone permissions.

Staff sign in once per page session. The sidebar uses the role returned by the API. The department workspace connects the priority queue, incident intelligence and action center. Map View opens the selected case’s citizen-shared coordinates on request. Cases without GPS show their stored jurisdiction and a regional overview. Messages, Reports and Audit use the authorized server scope.

The production build generates a service worker with an exact list of public static assets. Offline navigation opens a recovery page with a private, opt-in text draft and official assistance links. API calls, authenticated media and submitted reports use the network. Uploads and submissions need a server acknowledgment. The synthetic data and classification engine are unchanged by this interface update.

Run the responsive browser check with an activated virtual environment and a built frontend. Set `TRIVENI_TEST_BROWSER=msedge` to use an installed Edge browser.

```sh
python tests/e2e_responsive.py
python tests/e2e_operations.py
python tests/e2e_phase2.py
```

The shell adapts VERA’s command navigation, priority badges, light palette and map interaction to TRIVENI’s existing React components. [Reference command center](https://github.com/samyyy25/VERA/blob/8fcf15627b05e8972918415adeafd0bb2f653db8/frontend/src/components/admin/CommandCenter.tsx) · [Reference styles](https://github.com/samyyy25/VERA/blob/8fcf15627b05e8972918415adeafd0bb2f653db8/frontend/src/index.css)

Home photograph by Iamaritraghosh, resized to WebP and displayed cropped and tinted. The image adaptation retains CC BY-SA 4.0. [Original photograph](https://commons.wikimedia.org/wiki/File:Rumi_Darwaza_in_Lucknow.jpg) · [License](https://creativecommons.org/licenses/by-sa/4.0/)
## Three-device community demonstration

Run the reporter, neighbor and roads officer against one persistent synthetic workspace. The [launch guide and measured acceptance report](docs/THREE_DEVICE.md) includes the device URLs, scoped accounts, HTTPS setup, notification configuration and reset procedure.
