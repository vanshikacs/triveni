# TRIVENI stabilization report · 8 December 2026

For the 20 December integrated build, see the [local acceptance report](PILOT_TESTS.md).

**Hackathon acceptance passed using the production web build and local rules fallback.** The final run passed **23 backend test methods and five browser suites, with zero failures**. The live model, external responder communication and physical-device acceptance remain open. The Android device bridge reported zero attached targets. [Feature-by-feature results](FEATURE_AUDIT.md) · [Remaining blockers](KNOWN_LIMITATIONS.md)

## Verification record

| Check | Passed / failed | Evidence |
|---|---:|---|
| Database fixtures | 3 / 0 | Complete validation, repeated seed, evaluation isolation and rollback of a failed seed |
| Intelligence, adapter and intake | 10 / 0 | Safety, ambiguity, two provider protocols, invalid fields, model instruction boundary, timeout, correction, durable replay and linking |
| AI evaluation regression | 1 / 0 | Both frozen splits checked for missed emergencies, classification, routing precision/coverage and duplicate relationships |
| Integrated operations | 9 / 0 | 12+1 acceptance, concurrent duplicate submissions, late evidence, SLA, scoped access, reviewed adaptation, repeated danger, audit immutability and rate limits |
| Built browser suites | 5 / 0 | Phase 2 emergency and correction; citizen-to-recognition workflow; seven responsive widths and offline recovery; device input/installability/network; separate fictional archive |
| Synthetic evaluation | 2 splits completed | 30 regression and 20 independent cases across five language labels; missing provider explicitly recorded. [Detailed results](AI_EVALUATION.md) |
| Runtime and recovery | 4 load waves; 2 recovery checks passed | 185/185 successful HTTP requests, same-file process restart and separate restored-backup boot. [Raw measurements](stabilization-capacity.json) |
| Build, integrity and release | Passed | TypeScript and Vite production build, fixture validation, Git exclusion and 66 built files checked for configured secrets. Lint exited successfully with 18 warnings |
| Advisory review | Completed | npm reported zero findings. Four affected Python runtime packages were upgraded and the final 24-package check returned zero active advisories. [Security review](SECURITY_REVIEW.md) |

Counts use test methods and independently executable browser suites. Individual assertions, evaluation rows and HTTP requests are counted separately. No live inference or Agora session is counted as a pass.

## Defects repaired and regression evidence

| Priority | Finding | Repair and verification |
|---|---|---|
| P0 | New evidence of an already known hazard could leave a verified repair closed. A prior citizen confirmation could still appear as the current status | Re-escalate on renewed danger, include staff interpretations in screening and show the active incident state. Repeated flames after closure now appear in urgent review. Resolved-fire wording with ongoing smoke also retains its positive signal |
| P0 | An edit omitting incident ID could silently unlink a complaint. An area edit could leave a shared incident inconsistent | Retain membership for ordinary edits, validate common area/category and require an explicit split. Tests verified correction, reject, split and original/effective state |
| P0 | Post-resolution link corrections were blocked by the risk of losing historical proof | Snapshot completion evidence for each participant, migrate previous shares from audit references and keep feedback tied to its original incident. Splitting a previously resolved case preserves its history |
| P0 | Readiness could report healthy during a database outage. Validation errors could echo submitted data | Health now checks operational storage. Storage and validation errors produce bounded generic responses. Failed writes produced 503 without a receipt, followed by recovery |
| P0 | Current runtime dependency advisories | Updated Pillow, certifi, idna and python-dotenv in the project environment, recorded tested constraints and repeated image, HTTP and workflow tests |
| P1 | A desk could not be limited to a subset of its LGD areas | Added optional exact-area grants across reads, corrections and audit search. Same department, different village access was denied |
| P1 | Late evidence could not generate a new candidate. Rejected candidates remained displayed | Re-evaluate bounded local candidates on new citizen evidence, attach references and clear reviewed proposals. Similar wording in a different area remained separate |
| P1 | Pending routed cases were hidden by the review inbox filter. Some same-screen case links reused the previous selection | Include unreviewed recommendations in department filters and key detail navigation by case. Verified production case review and navigation routes |
| P1 | New photos/captions could be duplicated on a network retry. Some photo fetches had no deadline | Reuse evidence upload IDs until contents change, cap private photo fetch time, retain the receipt on retry. Verified image upload/view and interrupted complaint retry |
| P1 | Reopening, feedback volume and department ranking were incompletely represented | Include officer reopen history, weight ratings by incident and rank evidence-backed desk scores. Score decreased after dispute and duplicate recognition was rejected |
| P1 | Later danger could surface without an appropriate emergency desk. The compatibility analysis endpoint lacked recoverable ownership | Include jurisdiction-eligible review desks in the emergency brief and return private receipt data from the compatibility response. The supported citizen workflow uses the two-step receipt API |
| P2 | SQLite reads and writes contended, and seed configuration could select the wrong DB | Enabled WAL, indexed work/feedback/evidence lookups, batched caption retrieval and made the seed CLI read the same private environment as the service. Timed the final mixed workload |

## End-to-end acceptance

The API exercise reused the original synthetic data. Thirteen distinct receipts survived two seed runs. Twelve shared one reviewed repair, while the library report retained its own incident. A single crew performed the shared repair. Each citizen could review the selected completion evidence and give individual feedback. A reviewer awarded one five-point contribution. A disputed repair reopened and affected state metrics. A later correction separated a report and retained its previously shared evidence. The same exercise submitted a Hindi emergency, added an update and saved a staff interpretation and brief approval.

On the built mobile interface a citizen submitted a Hindi complaint and photo, recovered the receipt, viewed private evidence and confirmed a repair. An officer accepted and progressed the repair, submitted new proof, and a reviewer approved recognition. Both the citizen history and state audit showed the changes. A separate browser exercise preserved the original AI assessment across officer correction and review. Local role sessions required reauthentication after a new sign-in. Staff list and analytics views expose explicit refresh controls; visible case timelines also poll.

## Performance

Single Windows host, Python 3.13.6, Node 22.20, one Uvicorn process, temporary disk-backed SQLite. Each user issued one request per wave. The mix was 20% intake, 40% owner timeline, 20% desk inbox and 20% state dashboard. All 37 new submissions plus the setup case persisted. No external AI or government service was called.

| Concurrent requests | 200 responses | Wave elapsed | Intake p95 | Timeline p95 | Inbox p95 | State dashboard p95 |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 10 | 82 ms | 80 ms | 55 ms | 56 ms | 56 ms |
| 25 | 25 | 190 ms | 188 ms | 91 ms | 85 ms | 95 ms |
| 50 | 50 | 399 ms | 371 ms | 303 ms | 289 ms | 321 ms |
| 100 | 100 | 612 ms | 501 ms | 377 ms | 387 ms | 354 ms |

The server process reached **63.3 MiB peak working set**. Fallback processing took 1.60 ms median and 2.89 ms p95 inside the engine. An indexed receipt lookup on a reused connection took about 0.01 ms p95 over 100 reads. The single-writer database, request scheduling and per-incident aggregate queries contribute work outside classification. The test measured endpoint elapsed time; it did not profile the exact share attributable to each component.

Using a fresh Edge profile with browser caching disabled and service-worker fetch bypassed, one local navigation reached the load event in **108 ms** and the visible home assertion in **219 ms**. With 150 ms configured latency and 200,000 bytes/s throughput the corresponding values were **2,397 ms** and **2,454 ms**. In the final parallel browser regression run, home visibility took 1,688 ms locally and 2,707 ms under the same network throttle. These are individual observations under different machine contention. The 100-user burst does not establish sustained throughput or deployment capacity.

## Failure and device coverage

| Condition | Observed result |
|---|---|
| Provider missing, controlled timeout or invalid structured output | Case survives, fallback recorded, urgent floor retained, bounded model calls and manual correction available |
| Lost connection, unacknowledged submit, offline restart | Permitted text draft recovered. Retry reused the original submission key. No success banner on failed write |
| Unavailable DB, excess input or invalid file | 503, 413 or 422 as appropriate; no new case acknowledged on failed intake |
| GPS or microphone denied | Manual landmark and typing remained accessible. Simulated speech success populated an editable transcript |
| Map tiles or live calling unavailable | Stored location and direct emergency link remained; staff text and interpretation were available |
| Refresh, process restart and restore | Receipt and case work recovered after refresh. Same-file restart and backup restore preserved counts, private receipt and audit |
| Screen and input coverage | 320, 360, 390, 412, 768, 1024 and 1440 px; public and role-gated screens, overflow, mobile navigation targets, focus, installability and private-cache exclusion |

## Reproduce

Use the setup in [deployment](DEPLOYMENT.md). Install Playwright for browser testing and select an available Chromium browser. On Windows this run used `$env:TRIVENI_TEST_BROWSER='msedge'`.

```sh
npm run build
npm run lint
python -m server.datasets --check
python -m unittest discover -s tests -v
python tests/e2e_phase2.py
python tests/e2e_operations.py
python tests/e2e_responsive.py
python tests/e2e_device.py
python tests/e2e_demo.py http://127.0.0.1:8000/
python -m scripts.check_release
python -m scripts.evaluate_phase2 --output docs/stabilization-evaluation.json
python -m scripts.check_capacity --output docs/stabilization-capacity.json
```

The four operational browser suites create isolated services. The archive walkthrough uses the running site's separate fictional browser store. Run the capacity harness against its own loopback service. The [presentation script](DEMO_SCRIPT.md) covers the judge-facing workflow.
