# Known limitations and release decisions

This earlier release snapshot predates the account, media, recovery and channel work. Use the [current pilot assessment](PILOT.md) for present limitations.

**Hackathon scope.** The local end-to-end workflow is demonstrable with synthetic cases, reviewed routing, actual database writes and explicit rules fallback. Public deployment with real citizens remains blocked by the controls and integrations below.

| Priority for a public pilot | Area | Remaining limitation or dependency |
|---|---|---|
| P0 | Emergency operations | TRIVENI raises review flags and displays the official 112 channel. There is no emergency-service dispatch contract, responder roster, ETA feed or staffed response guarantee. Operators must use official channels for real danger |
| P0 | Identity, privacy and operations | Citizen access relies on possession of a private receipt. Account registration, account recovery, named federated staff login, MFA, data retention policy and independent audit custody need an approved design |
| P0 | Hosting | Durable storage, host encryption, access controls, backup custody and recovery objectives require verification on the chosen host. Local restart and restore passed |
| P1 | Live model | No configured provider key. Hybrid quality, latency, live error handling and billed cost are unmeasured. Provider-protocol tests used controlled responses. The deployed fallback always permits human review |
| P1 | Emergency language coverage | The 50 synthetic items cover five language labels, with 15 emergencies. Independent field adjudication, new dialect samples, code-switching, real transcripts and broader negation/conflict cases are needed |
| P1 | RELAY | Case messages and staff interpretations work. Live Agora calling, responder joining, automated translation, recorded audio and an independently generated conversation brief require an authorized integration. Adding an Agora key alone would not enable these features |
| P1 | Device and accessibility | The Android bridge reported zero attached targets. Mobile/desktop browser emulation, simulated speech callbacks, permissions, PWA diagnostics and keyboard checks passed. Real ASR quality, camera capture, GPS accuracy, talkback and installation on a physical handset remain unverified |
| P1 | Geographic authority | Fifteen official LGD entities are represented. Fourteen project-defined desks, SLA policies, eligibility and Jan Samman points are demonstration data. Official routing, accreditation and rewards require government approval |
| P2 | Citizen experience | Analysis appears after durable receipt. A separate pre-submission AI preview is missing. Some text remains English in Hindi mode. Private drafts are opt-in and text-only. Losing the private receipt can prevent access to case history |
| P2 | Linking and recognition | The local matcher examines up to 250 nearby-in-time candidates in the same LGD area. Generic or unmentioned landmarks can lead to abstention. Corrections require staff review. An award is unique per case and reviewed evidence; anonymous receipts cannot establish person-level uniqueness |
| P2 | Scaling and availability | The model job is in-process with a reclaimable lease. Interrupted work can require a manual retry. SQLite serializes writes, dashboards enumerate incidents, some aggregates query each incident and live updates poll. There is no sustained statewide capacity test or distributed quota |
| P3 | Tooling | Lint completes with existing React warnings. FastAPI's test client emits a deprecation notice for the installed HTTP client. Use a clean runtime environment for deployment |

Previously recorded audit rows remain immutable and can lack newer state or reason fields. A database administrator with filesystem access remains inside the trust boundary. The fictional transformer walkthrough uses local fixture metrics and simulated actions. The ordinary citizen, officer and state routes use persisted operational data.

See the [feature matrix](FEATURE_AUDIT.md), [security review](SECURITY_REVIEW.md) and [deployment procedure](DEPLOYMENT.md).
