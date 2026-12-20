# TRIVENI AI architecture

## Shared complaint record

```mermaid
flowchart TD
    Web[Web and Android PWA] --> Intake[Canonical FastAPI intake]
    Audio[Reviewed transcript and optional recording] --> Intake
    WA[Signed WhatsApp webhook] --> Conversation[JanVaani confirmation and replay handling]
    Voice[Telephone speech and keypad] --> Conversation
    Conversation --> Intake
    Intake --> DB[(SQLite on a persistent volume)]
    DB --> Triage[Leased analysis and recovery worker]
    Triage --> Review[Structured extraction or multilingual fallback]
    Review --> Routing[Jurisdiction check and incident candidates]
    Routing --> DB
    Staff[Officer review and department casework] <--> DB
    Citizen[Citizen history, messages and feedback] <--> DB
    DB --> Outbox[Notification and delivery queues]
    Outbox --> Providers[Configured messaging and email providers]
    Providers --> Callbacks[Authenticated delivery updates]
    Callbacks --> DB
    DB --> Admin[State administration and redacted receipt trace]
```

A web preview can run before registration. An accepted submission commits its original text, incident reference, provenance, selected media, account link and safety screen together. Classification runs after that commit. A worker reclaims abandoned processing leases and scans for older receipts awaiting analysis. Channel adapters confirm the report through the same intake function. Officers can change a case's incident membership while retaining its individual receipt and audit history.

The pilot reference includes the physical schema, API contract, test evidence and release conditions. [Pilot evaluation](docs/PILOT.md)

## Command center and channel integration

VERA reads a role-scoped incident projection at `GET /api/officer/command-center`. Case detail joins assessment evidence, reported observations, work state, case events and audit references. Maps load street tiles on request in staff mode. RELAY participant counts come from expiring membership records. Browser-only exercise activity has a separate session-storage namespace.

Migration 006 adds parent-child relations, withdrawn splits, verification decisions, image fingerprints, inspection assignments, notification delivery and conversation state. Independent civic clauses create child cases in the assessment transaction. Each child keeps an excerpt and the parent ownership boundary. The operations inbox excludes active parent containers and withdrawn children. The citizen timeline derives overall completion from every active child.

JanVaani stores keyed channel identities and idempotent message receipts. Confirmation persists the case before inference. Telephone and WhatsApp webhooks authenticate provider requests. Browser channel exercises resolve SQLite connections to a separate sibling database through a request-local context. Jury scenarios retain the existing disposable worker snapshots.

The notification outbox is written with the triggering audit event. A lifespan worker leases queued items, retries temporary delivery failures and periodically records first-review reminders. The default transport records a local sandbox result. SMTP acceptance and internal acknowledgement are tracked separately.

The FastAPI service serves the compiled React application and the /api routes from one origin. SQLite in WAL mode holds individual citizen reports, shared incidents, reviewed work, per-case evidence, feedback, contribution consent and append-only decision events. An incident can have twelve reports and one crew assignment. Case ownership continues to control private attachments, messages and feedback.

## From report to resolution

1. Jan Seva accepts typed or edited dictated text, an optional photograph, landmark, verified LGD selection and an explicitly selected incident position. GPS permission reveals a device position. A separate action confirms it as the incident site.
2. The API reserves a case and receipt in a transaction. The explicit SOS path and multilingual safety screen run immediately. A citizen can open 112 even when the service is unavailable. A retried request with the same receipt recovers the same case.
3. The backend normalizes the report, retrieves taxonomy examples and eligible internal desks, optionally calls a configured model, and validates structured output, source quotations and jurisdiction. Timeouts, output limits, a two-attempt ceiling and a per-provider circuit breaker bound inference. Optional embeddings rerank the evidence-qualified shortlist. A model cannot commit a merge or dispatch.
4. VERA aggregates priority incidents. RELAY starts a scoped case consultation. A supporting desk acknowledges its own invitation before entering a different desk's room. Each translation, human correction and handover retains attribution. The model translation is an editable draft. Browser speech recognition and playback depend on installed voices, permissions and connectivity.
5. Vibhag Connect owns the shared work item. Resolution requires fresh officer evidence. Citizens confirm or dispute it individually. A dispute reopens the repair. Reviewed routing examples and versioned rule activation require separate authorization.
6. Drishti aggregates stored incidents by period and jurisdiction, with drill-down and protected CSV export. The eight-week forecast needs 56 days of coverage, at least 20 recent incidents and six populated weeks. Jan Samman counts reviewed, consented civic contributions. Scorecards exclude urgent/sensitive categories, compare the same category and period, and require five incidents. A ranked score additionally needs five rated incidents and a comparable peer. The demo weights are 30% first-review compliance, 35% citizen-verified closure, 25% mean citizen rating and 10% absence of disputes.

## Operations and optional integrations

The public directory contains 15 sourced LGD entities, 14 internal desks and demonstration SLA policies. The two evaluation files remain separate from the 150 synthetic intake examples. New database objects are additive. Endpoints return a request ID and disable private caching. Dashboards poll the backend. Primary reports remain durable during model or media outages.

The resource overlay accepts a private JSON array at TRIVENI_RESOURCE_DIRECTORY. Each record supplies name, kind, verified location_id, lat, lon, accuracy_m, HTTPS source and verified_until (Unix seconds). Only current records in visible incident jurisdictions appear. Optional satellite tiles use a public HTTPS template with {z}, {x}, {y} and attribution. Optional routes use an approved public HTTPS link with {lat} and {lon}. Staff choose to share their position per incident for five minutes. The tactical map groups nearby incident pins at each zoom level. An accuracy circle uses the submitted GPS estimate.

Agora media tokens are server-signed for a room and UID. Optional voice interpretation requires a deployed interpreter-only agent with model, languages and interruption behavior configured by the operator. A participant explicitly shares their own microphone. The server limits the provider session to two minutes, subscribes to that speaker's UID and queries provider status. The preview service and its processing region require a deployment decision before real citizen use. [Agora Platform session guide](https://docs.agora.io/en/ai/platform/get-started/start-stop-agent)

## Scale and operating costs

The current single-service SQLite design fits a small demonstration. At pilot scale, use PostgreSQL with scoped identities, a transactional outbox, durable workers, private object storage, shared rate limits and a monitored backup/restore schedule. Horizontal instances cannot safely share the current SQLite file or in-process provider limits.

This release exercised 10, 25, 50 and 100 concurrent synthetic requests against a loopback service. All 185 returned HTTP 200. The 100-request burst took 1.112 seconds (about 90 requests/s over that burst). Peak server RSS was 67.9 MiB. SQLite transaction contention, aggregate queries and background processing affect end-to-end latency. Restart and fresh-file backup restoration recovered the test case. This benchmark excludes external model inference, video and internet traffic. Population size does not determine concurrent users. [Release capacity measurements](docs/product-capacity.json)

Run `python -m scripts.estimate_cost` or pass `--assumptions private-costs.json`. The calculator prints each rate, volume and allocation. The API fallback measurement incurred $0 in model fees. Actual Railway, network and staff costs have not been measured. Illustrative assumptions yield $24.43/month for 1,000 reports and 40 communication sessions and $1,157.68/month for 100,000 reports and 4,000 sessions. Each additional three-minute interpreted session contributes about $0.0484 in that scenario. These are planning estimates, not vendor quotes or demonstrated capacity. [Local capacity measurements](docs/stabilization-capacity.json)
## Cross-device community verification

The case audit and incident workload drive private citizen and department updates. Opted-in local infrastructure reports create a separate locality-scoped issue with private observations and durable recipient notices. Foreground clients wait on authorized HTTP cursors. A separate optional outbox handles Web Push. [Event flow, data relationships and delivery guarantees](docs/THREE_DEVICE.md#data-and-delivery)
