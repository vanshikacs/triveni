# TRIVENI product completion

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
