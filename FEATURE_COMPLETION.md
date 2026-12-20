# TRIVENI product completion

The current release matrix, test results and external dependencies are in the [pilot evaluation](docs/PILOT.md). The entries below document earlier releases.

## VERA screenshot integration · 8 December 2026

The release began at commit `02b34258516e` with a clean working tree and a verified full-history backup. The citizen home has a direct entry to the fictional VERA preview. Staff sign-in opens the same layout with scoped records. The nine screenshot destinations are available from the persistent sidebar. Existing case management, state oversight and RELAY remain accessible from More workspaces.

| Feature and source | Implementation | Verification and status |
|---|---|---|
| Command Center, VERA overview and continuation screenshots | Header and mode control, notification drawer, four metrics, four shortcuts, five-stage triage, queue, distribution, sector workloads, map and timeline | Implemented and tested. Database-backed staff values and a labelled six-incident exercise. |
| Incident queue, VERA | Search, risk/category/status filters, priority/date sorting, card/table layouts and drill-down | Implemented and tested. |
| Response Orchestrator, VERA and RELAY | Incident selector, source evidence, urgency, GPS accuracy, intelligence, briefing, independently acknowledged assistance and case audit | Implemented and tested. Real dispatch requires government authorization. Arrival estimates and available unit counts require verified agency sources. |
| Live updates, VERA | Case-bound staff/citizen feed, author groups, quick replies, photo evidence, telemetry and map | Implemented and tested. Live mode uses actual case permissions. |
| Tactical map, VERA | Leaflet pins, risk and category filters, resource overlays, location accuracy, incident information, feed and timeline | Implemented and tested. Satellite and external directions need configured sources. External street tiles depend on connectivity. |
| Video Rooms, VERA and RELAY | Incident room register, member counts, scoped join, incident brief and optional RTC | Implemented and tested for membership and unavailable-provider recovery. Two-device audiovisual verification requires Agora credentials. Exercise room membership is demonstration only. |
| Authorities, reports and analytics, VERA | Searchable local authority directory, demonstration review targets, filtered incident CSV, daily inflow, risk distribution, throughput and recorded review/resolution times | Implemented and tested. The directory identifies internal desks. |
| Intelligent splitting, TRIVENI | Independent, clearly evidenced civic clauses become separately routable tickets. Their citizen can inspect and respond to each ticket. A reviewer can withdraw a mistaken split with a reason. | Implemented and tested for the road/water/streetlight scenario, independent assignment, privacy and parent completion guard. Complex or ambiguous splits and ticket-specific repair forecasts need further validation. |
| JanVaani, master brief | Microphone/file capture, editable transcripts, device spoken replies, signed Twilio calls, Meta text/location/photo/voice intake, receipt/status flows, optional SMS/assisted transfer, isolated channel exercise | Exercise, signature handling, call flow, image/location and missing-provider paths tested locally. Live telephone, WhatsApp, SMS and transcription need credentials. Opt-in spoken WhatsApp status needs a TTS key. Proactive outbound status templates remain partial. |
| Verification and AI governance, master brief | Evidence signals, verification queue, supervisor-only confirmed-invalid decisions, reasoned appeals and confusion matrix over reviewed cases | Implemented and tested for an appealed false positive. Additional independent fraud labels and anti-abuse validation remain necessary. |
| Quarterly inspections, Drishti | Quarter-specific recurring incident evidence, supervisor assignment, officer findings, follow-up and audit | Implemented and tested; causal conclusions depend on field inspection. |
| Department notifications, master brief | Durable outbox, review reminders, scoped in-app notices, acknowledgement, bounded SMTP retries and sandbox delivery | Implemented and tested for sandbox delivery and acknowledgement. External SMTP requires credentials and authorized addresses. |
| Citizen recognition, original TRIVENI | Receipt ownership, feedback, evidence-based recognition and public consent continue to use the existing lifecycle | Implemented and tested in the citizen-to-department browser regression. |
| Jury, TRIVENI | Eight private exercises including splitting, quarterly inspection and phone intake | Implemented and tested in disposable databases. |
| Hosting, Railway | Production build and same-origin FastAPI/static serving on localhost; existing public health URL returns HTML | Local release verified. Existing Railway service linkage, deployment credentials and persistent-volume verification remain outstanding. |

### Test evidence

- `python -m unittest discover -s tests` passed 35 backend tests. The new suite checks the command-center projection, access boundaries, independent children, citizen appeals, quarterly assignments, signed calls, WhatsApp media handling with a test transport, sandbox delivery and isolated jury scenarios.
- `tests/e2e_vera.py` exercised all nine views, approvals, persisted exercise updates, filtered map pins, video room state, a one-record CSV export and channel registration. It checked 360, 390, 412, 768, 1024 and 1440 CSS-pixel widths, verified upload fallback, posted a signed-in officer update visible on the citizen timeline, and acknowledged the department notification. [Desktop overview](docs/screenshots/vera-command-center.png) · [Incident queue](docs/screenshots/vera-incident-queue.png) · [Mobile overview](docs/screenshots/vera-mobile.png).
- `tests/e2e_responsive.py`, `tests/e2e_operations.py`, `tests/e2e_product.py`, `tests/e2e_phase2.py` and `tests/e2e_device.py` passed in Edge. They cover the citizen-to-department lifecycle, private jury, sign-in, emergency review, device permissions, offline recovery and mobile layout. Browser device tests emulate hardware.
- `npm run build` passed. The measured local mixed API load and database restart/restore checks are recorded in the [capacity results](docs/command-center-capacity.json). Provider-billed inference and media were outside the measured run.

The separately reserved legacy replacement work still requires approval. The proposed changes and their verification criteria are in the reserved-phase table below.


Checkpoint 335e04b, clean main, full-history Git bundle verified before editing. The public Railway host returns identical HTML for /, /api/health and /api/recognition. Local requests reach FastAPI and the persistent database. Railway control-plane and volume verification are pending connection. See the [tested baseline](docs/FEATURE_AUDIT.md) for individual features, persistence and tests.

| Feature and source | Priority | Existing functionality | Required completion | Implementation and evidence | Status at intake | Dependency |
|---|---|---|---|---|---|---|
| Jan Seva, TRIVENI | P0 | Receipt, voice/text/photo, GPS, tracking, owner feedback | Distinct emergency path, location consent and communication | Report, CaseHistory, /api/cases | Working and tested | Browser permissions |
| Intelligence, TRIVENI | P0 | Five-language safety, structured extraction, reviewed routing and linking | Extended brief, circuit breaker, API evaluation | intelligence.py, model.py, cases.py | Provider credentials required | Server LLM key |
| VERA | P0 | Urgent queue, human approval, evidence map and timeline | Independent assistance requests, responder workflow | Department, operations.py, /api/officer/incidents | Partially implemented | Staff credentials |
| RELAY | P0 | Messages and human interpretations | Authorized room lifecycle, updated signals, handover, optional media | CaseHistory, /api/cases/{id}/timeline | Partially implemented | RTC provider for live media |
| Vibhag Connect, TRIVENI | P1 | Three panes, ownership, SLA, transfers, repair and feedback | Supporting desks and protected report export | Department, governance.py | Working and tested | Directory and desk access |
| Drishti, TRIVENI | P1 | Reviewer analytics, recurrence and quality | Trends, period and scope filtering, preventive planning | State, /api/state | Partially implemented | Sufficient observations |
| Jan Samman, TRIVENI | P0 | Reviewed contribution, consent, district counts | Repair production routing, publish privacy-preserving scorecards | CaseHistory, /api/recognition | Failed test on Railway | Persistent backend service |
| Jury sandbox and impact, TRIVENI | P1 | Fictional transformer demonstration | Five connected guided exercises and pilot proposition | Walkthrough routes | Functional demonstration | Synthetic records only |
| Security and deployment, TRIVENI | P0 | Scoped desk tokens, SQLite, audit, tested restore | Role profiles, expiring sessions, Railway release and smoke | cases.py, main.py | Partially implemented | Existing Railway service and volume |
| Dispatch and official awards, VERA / TRIVENI | P0 | Official phone links and demo policies | Authorized agencies and verified acknowledgments | Priority, Jan Samman | Government integration required | Government agreements |

The five mechanisms reserved for replacement remain isolated in fictional flows or upstream source. See the [reference inventory](docs/operations.md).

## Release disposition

| Feature | Implemented and exercised locally | External or remaining limit |
|---|---|---|
| Citizen portal and location | Separate emergency/civic entry, optional pseudonymous account and receipt recovery, explicit device-to-incident confirmation, manual pin, photo evidence, editable dictation, light/dark appearance, installed-app recovery | Real handset microphone quality and dialect-specific recognition need device testing |
| Intelligence | Persist-before-inference, safety floor, source clauses, jurisdiction gating, dual provider adapters, output cap, bounded retries and provider cooldown, manual queue, protected retry, provisional semantic reranking | Live provider inference, embeddings accuracy and costs require configured keys and independent field labels |
| VERA | Human-reviewed priority queue, scoped card/table and filters, original evidence, independent police/fire/medical/municipal desk decisions, handovers, reported GPS and accuracy, clustered map, expiring staff positions | External resource registry, satellite tiles, routing and emergency services need verified sources and agreements |
| RELAY | Per-case text rooms, participants, timestamped observations, editable speech, TTS, reviewed translation, source-linked factual corrections, explicit media consent and fallback | RTC and voice-agent protocols implemented; live two-device media, interpreter quality and regional approval pending |
| Vibhag | Scoped assignment/acknowledgment, clarification, transfer, progress, evidence-based submission, individual confirmation/dispute, reopening, linked work orders, protected CSV and audit | Demonstration SLA policies and private staff credentials |
| Drishti | Filters and authorized drill-down, monthly counts, resolution statistics, backlog, forecast thresholds, seasonal sample gate, grounded planning brief, reviewed routing rule adoption | Historical data may be insufficient for forecasts or seasonal inference |
| Jan Samman | Reviewer-verified contributions, opt-in counts, owner history, printable demonstration certificates, monthly totals, district/state scorecards with minimum samples | Public Railway API still misrouted on last check; rewards and department weights are demonstration policy |
| Guided demonstration and funding | Five isolated backend tours, one-session reset, impact measures, pilot and funding proposition, scenario cost calculator | No public operational capacity or ROI claim |
| Security and operations | Expiring account/staff/room sessions, scoped desks, read-only users, audit, upload validation, fixture isolation, existing-volume release guard | Agency SSO, encrypted production retention, independent security review and off-system immutable audit remain deployment work |

## Verification record for this release

The regression suite passed 28 dataset, intelligence, operations and coordination test methods. A separate clean Python environment installed the constrained deployment requirements and passed the release-entrypoint test, bringing the total to 29. The entrypoint test verified same-origin HTML/JSON, an existing volume, refusal to create a missing database, a preserved sentinel table, and receipt recovery after restarting. The shared development environment inherits an unrelated Streamlit/Pillow incompatibility; the clean release environment passed pip check.

Six compiled-browser suites passed, including the archive, all core citizen/department stages, guarded routes, mobile widths 320–1440, connectivity recovery and the new jury and room UI. An initial parallel browser run timed out when the citizen refreshed before the officer's completion write was acknowledged. The test now waits for the actual write response and passed on rerun. The production build and lint completed. Lint still reports React warnings, and Vite flags the optional Agora SDK chunk (about 431 kB compressed). It is loaded on media opt-in. Dataset validation, secret exclusion and production dependency checks passed. Live provider and public release tests are separate acceptance gates. [Endpoint evaluation](AI_EVALUATION.md) · [Restart, restore and load measurements](docs/product-capacity.json)

The local test suites cover the fifteen acceptance scenarios through the following entry points.

| Scenarios | Evidence |
|---|---|
| 1, 2, 3 · civic, multilingual and 12+1 duplicate | test_intelligence, test_operations, test_product, e2e_phase2 and e2e_operations |
| 4, 5, 6 · emergency, consultation and multiple agencies | test_product, e2e_product, e2e_phase2 and the isolated emergency tour |
| 7, 8, 9, 10 · reviewed correction, repair, dispute/reopening and recognition | test_operations, e2e_operations, e2e_phase2 and the correction/recognition tours |
| 11, 12, 13 · model outage, connectivity and access boundaries | test_intelligence, test_product, test_operations, e2e_device and e2e_responsive |
| 14, 15 · mobile, persistence and deployment contract | e2e_device, e2e_responsive, test_serve and scripts.check_capacity. Hosted volume acceptance pending |

## Legacy phase held for approval

| Current implementation and reason for replacement | Proposed replacement and dependency | Impact and verification |
|---|---|---|
| VERA fixed ETAs occur in the upstream fictional flow. They cannot establish real vehicle arrival. | Partner-provided positions and routing with age/uncertainty. Requires verified operator feed. | Preserve jury pacing separately. Verify stale GPS, no route and outage. |
| Fictional dispatch confirmations lack a government acknowledgment. The live app records internal desk decisions. | Authorized dispatch contract with correlation IDs and actual acknowledgment. | Test timeout, denial, replay and independent agency statuses. |
| Archived public role switching illustrates sample screens. Live routes require staff sessions. | Replace the archived switch with scoped disposable demo identities once approved. | Retest jury access, role expiry and isolation from ordinary records. |
| The upstream simulated agent connection cannot verify participation. The new optional room adapter is separate. | Retire the simulated path after credentialed, two-participant live acceptance of the real RTC/agent APIs. | Test join, status confirmation, mute, stop, disconnect and recovery. |
| Fixed accident summaries in the source walkthrough lack evidence provenance. Live case briefs use report evidence and attributed updates. | Replace the archived fallback with a replay of the synthetic evidence timeline. | Compare unknown quantities, negation, late messages, corrections and translated observations. |
