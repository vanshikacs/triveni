# TRIVENI AI jury release review

**8 December 2026 · local release candidate.** Use the [populated jury workspace](http://localhost:5174/#samman) for the presentation. Use the [regular application](http://localhost:5173/) for operational testing. The pre-change Git checkpoint is `3f7510c` on `release/triveni-integrated-20261208`. The regular local database contained 16 cases before and after migration 010. SQLite quick-check returned `ok` and the foreign-key check returned zero violations.

## 1. UX corrections

Jan Samman now opens with the trophy, “Good citizenship deserves recognition,” achievement level, four KPIs, progress, three achievements and collapsed scoring details and history. The department page puts horizontal ranked rows directly below category, district and period controls. The first rank uses gold, other scores use burgundy, and equal scores retain equal rank. Advanced filters and staff diagnostics expand on demand. Browser captures were compared with both supplied references. [Earlier department screen](screenshots/before-department-ranking.png) · [Recognition in dark mode](screenshots/jury-recognition-dark.png) · [Recognition in light mode](screenshots/jury-recognition-light.png) · [Department leaderboard](screenshots/jury-departments-dark.png) · [Phone recognition](screenshots/jury-recognition-mobile.png) · [Phone departments](screenshots/jury-departments-mobile.png)

## 2. Existing feature inventory

| Condition | Release treatment |
|---|---|
| Working | Preserved receipt intake, review, incident identity, maps, timeline, authorization, feedback, emergency handoff, recognition, state oversight, PWA and existing scenario exercises. |
| Working but confusing | Simplified recognition, department filters, case cards and navigation from a recorded exercise. |
| Incomplete | Added current-record speech, staff-message speech, transcript controls, a populated recording fixture and scoped playback tests. |
| Duplicate | The citizen and staff pages consume the same performance service. Voice replies use the existing case conversation, attachment and audit pathways. |
| Misleading | Withheld unearned ranks, separated recognition points from civic quality, corrected unresolved integrity flags affecting recognition, and distinguished reported positions, officer findings and proposed incident links. |
| External dependency unavailable | Local voice synthesis and labelled rule-based triage support the presentation. The product shows transcript, retry, manual review and provider status where applicable. |

## 3. Citizen experience

Hindi, Hinglish, English, Awadhi and Bhojpuri report examples pass through intake assessment. The citizen can edit the original wording, choose the actual incident location, inspect the assessment, register, and return with the same receipt. The case detail retains individually actionable children. A citizen can hear a status summary at registration, in My Complaints and in detail. The official update player reads the department’s actual message. Private clarification can include recorded audio, an editable transcript and a photo. Public recognition is opt-in.

## 4. Staff experience

The overview exposes new and in-progress work. The department desk shows scope, urgency, elapsed time, assumed SLA, radio/room options, evidence and action history. Authorized staff can acknowledge, assign, record progress, request clarification, add evidence and submit a repair for citizen confirmation. Staff and citizens read the same stored message and incident. A reopened repair returns to active work. The map distinguishes a reported location from confirmed field information. Quarterly oversight shows recurrence, missed review deadlines and evidence links. A human finding and follow-up are stored separately from the proposed cause.

## 5. Recognition and department ranking verification

The loopback-only exercise builds six fictional, opted-in citizen accounts and 96 reviewed service records across four categories and four real LGD village areas. It uses the standard intake, responsibility, progress, evidence, repair, confirmation and quality-review services. Eight of those repair records include a subsequent dispute. It also contains a historical inspection, an appealed verification referral, an open Bhojpuri case, a three-ticket report, and the 12-plus-one pipeline scenario. The launcher makes a new SQLite file and a private starting snapshot. Reset restores only that exercise.

At reset the recording citizen earned **66.9/100**, **48 points**, and **rank 5** in both eligible populations. Harpalpur scored **100**, Baharamau **96.7**, Bali Pur and Chakdoma **44.3** each in the water cohort. These values were read from the APIs and checked against the displayed cards. Quality reviews determine the level. Remaining points on the progress bar refer to that quality score. Accumulated recognition points have their own ledger.

The department benchmark groups by district, category, severity, area type, complexity and workload. Public scores need sufficient verified outcomes, ratings and assessable deadlines. The four categories, district selector, period selector, award on eligible confirmation and reversal on reopening were exercised. The recording case is P2. A single P2 repair can change citizen points while leaving the P3 cohort’s ranking intact. [Scoring policies](../server/score_policy.py) · [Performance service](../server/performance.py) · [Fixture](../server/showcase_fixture.py)

## 6. Regional language and speech

The five water reports each reached the rural drinking-water desk in the selected village with the expected language. One assessment was reused for registration and retry. Genuine English and Hindi audio was synthesized locally, checked as mono WAV with over one second of samples, decoded and played by Edge. The browser exercised play, pause, resume, replay, stop, Hindi transcript selection, official staff-message playback and reload. Freshly requested summaries reflected progress, completion evidence, citizen verification and reopening.

Speech access uses the same case authorization as text. Unsupported regional voices keep an original-language transcript. Browser fallback requires an installed matching local voice. A configured remote synthesizer requires explicit playback consent. A transcript fingerprint detects intervening record changes, and provider failure returns a readable state. Native-speaker intelligibility testing, physical Android audio output and external provider voice quality remain open. [Spoken-status service](../server/status_audio.py) · [Speech and ranking browser test](../tests/e2e_jury_release.py)

## 7. Routing, splitting and merging

The regression engine proposed 25 correct departments with five abstentions. The independent set produced 18 correct suggestions and two abstentions. The broad structured extraction path still requires a configured provider. Preview shows proposed independent child categories, including the shared Hinglish predicate “streetlight aur road dono kharab hain.” A three-fault receipt creates separate water, road and lighting tickets. Reviewed manual splitting, withdrawal and correction preserve the original. Three labelled duplicate pairs were correctly proposed on regression. The independent set contains no positive duplicate pairs. In the 12-plus-one casework exercise an officer confirmed the shared pipe identity and retained the separate library incident.

## 8. Responsible AI results

| Existing evaluation cohort | Browser baseline | Backend safety and routing rules |
|---|---|---|
| Regression, 30 reports | 12/30 classifications, 1/7 emergencies | 30/30 categories, 7/7 emergencies, 25/25 proposed routes |
| Previously sealed independent set, 20 reports | 6/20 classifications, 0/8 emergencies | 20/20 categories, 8/8 emergencies, 18/18 proposed routes |
| Six synthetic split checks | — | TP 1, TN 3, FP 0, FN 2. Recall 33.3%. Missed independent faults require officer review. |
| Six synthetic integrity checks | — | TP 2, TN 3, FP 0, FN 1. Precision 100%, recall 66.7%, F1 0.8. One deliberately invented report passed the screening rule. |

Emergency false negatives were zero for the backend on these 50 labelled reports. The safety-rule P95 was about 5 ms on regression and 11 ms on the independent set. Rule inference had zero external API cost. Live LLM evaluation recorded `missing_credentials`. The release has no measured model accuracy, latency or cost. Evaluation exposes one-vs-rest classification and severity matrices, suggestions versus abstentions, language slices, and precision, recall, F1 and error rates. A case with mismatched locations can receive a false integrity flag. The recording database includes a citizen appeal, a field explanation, and a corrected genuine finding. The live matrix counts adjudicated cases in the officer’s scope. It reports the fraction of accessible cases that officers have adjudicated. The exercise’s live matrix contained one false positive and one true negative, with the appeal history intact. These small synthetic exercises establish regression behavior. Field performance requires independent real-world validation. [Machine-readable predictions and metrics](product-engine-evaluation.json) · [Evaluation runner](../scripts/evaluate_phase2.py)

## 9. Security, regression and capacity

The production web build succeeded. Forty-five backend tests and eleven browser suites passed during the release review. The browser suites covered Phase 2, operations, product, accident, VERA, consolidation, responsive layouts, device behavior, premium UX, the legacy walkthrough and the populated recording. Tests covered role and receipt scope, restricted message attachments, retry idempotency, reviewed corrections, offline drafts, routing and reopening. Responsive checks exercised seven widths from 320 through 1440 pixels. The release scanner checked 87 built files against configured secrets. Lint returned zero errors with warnings. Vite still warns about the lazy-loaded video SDK’s size.

A separate run submitted 185 local requests in waves of 10, 25, 50 and 100. All returned HTTP 200. At 100 concurrent requests, endpoint P95 ranged from 5.62 to 6.49 seconds. Peak process RSS was 67.2 MiB. Restart and independent backup restore checks passed. This measures a single local process with a small database. Additional load, durability and recovery testing is needed before a district pilot. [Capacity results](jury-capacity.json) · [Capacity harness](../scripts/check_capacity.py) · [Workflow tests](../tests/test_final_workflow.py)

## 10. Jury readiness and judging evidence

| Criterion | Evidence to show |
|---|---|
| Outcome against use case · 20% | Follow a regional report from intake to desk, repair evidence, citizen confirmation and reopening. |
| Technical execution · 20% | Show scoped APIs, persisted receipts, one incident for 12 linked cases, authorization, safe retries and restoration. |
| Working solution · 20% | Use real pages and transactions, 45 backend tests, verified audio and the populated recording fixture. |
| Innovation · 15% | Play an accessible current-status summary, inspect independent child tickets and show an appealed integrity flag. |
| Scalability and production path · 15% | Show local concurrency measurements, SQLite limits, backup verification and the outstanding Railway volume check. |
| Responsible AI · 10% | Show emergency recall and abstention together with splitting misses, human corrections and unavailable live model measurements. |

The [four-minute recording guide](../JURY_DEMO.md) lists all eight scenes, entry points, fallback steps and reset instructions.

## 11. External dependencies

Live extraction needs server-side `TRIVENI_LLM_API_KEY`, a model identifier and the configured provider endpoint. External speech recognition and synthesis need `TRIVENI_STT_API_KEY` and `TRIVENI_TTS_API_KEY`. Enable only tested languages through `TRIVENI_TTS_LANGUAGES`. The exercise’s local eSpeak NG dependency is optional and separate from the production image. Live WhatsApp, telephone, mail, RTC, verified resource feeds and partner emergency-service delivery require authorized credentials and end-to-end provider validation. Channel sandboxes demonstrate intake. Official 112 remains a direct user-initiated call. No model was trained or downloaded for this release. [Environment reference](../.env.example)

## 12. Railway decision

**Local review candidate. Deployment is on hold for owner review.** The Dockerfile builds the frontend and starts `python -m server.serve`. Startup binds the injected `PORT` and checks that `TRIVENI_DATA_DB` points to an existing database under `RAILWAY_VOLUME_MOUNT_PATH` on Railway. Local JSON health and staff authentication passed. The public Railway health URL returned frontend HTML. Remote API connectivity, the identity of its mounted database, backup and production secrets remain unverified. The container itself was not built on this host. No Railway deployment, push or production database change was made. [Deployment and rollback instructions](../DEPLOYMENT.md) · [Startup implementation](../server/serve.py)

