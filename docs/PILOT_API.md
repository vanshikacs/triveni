# HTTP integration guide

Use the same HTTPS origin for the web bundle and FastAPI where possible. The operational namespace is `/api`. The gated showcase proxies its own API under `/jury-workspace/api` and uses separate credentials and storage.

The interactive reference is at `/docs`. The exported OpenAPI file includes every declared operation, methods, parameters, request constraints and available response schemas. Auth headers are optional in some generated schemas because a handler accepts either a staff session or a citizen receipt. The backend checks the actor and object on protected requests. [Machine-readable contract](openapi.json)

| Operation under /api | Request and result |
|---|---|
| POST /citizen/register | Send alias and passphrase in the password field. Save the returned recovery code. Duplicate alias returns 409. |
| POST /citizen/login | Same credentials. Returns a one-hour bearer session and personal receipt grants. POST /citizen/receipts with the bearer recovers current receipts for that session. |
| POST /citizen/recovery-code | Signed-in citizen rotates the offline code. Only the new code is returned. |
| POST /citizen/recover | Send alias, new password and recovery_code. Success returns a replacement code, revokes account sessions and invalidates prior account-derived grants. |
| GET or POST /citizen/profile | Read or update authenticated language, display name, district, privacy, interface and notice preferences. Photo is a separate private resource. |
| POST /intake-preview | A new request UUID and a private high-entropy X-Case-Token identify a draft. Send text, optional LGD ID/location, preferred language and clarification answers. Returns an assessment and possible question. |
| POST /cases | Send the reviewed draft with its UUID and receipt token. Include the citizen bearer for account linkage. Returns the durable case ID and processing stage. Replaying the same submission returns the same ID. A conflicting payload returns 409. |
| POST /cases/with-media | Same intake contract, plus base64 JPEG/PNG up to 12 MiB and 32 megapixels and/or a recording up to 2 MiB. An authenticated reporter can set share_local_issue. The original file and its normalized copy are stored with the receipt. Invalid media prevents admission. |
| GET /live/{audience} | Bearer session with staff or citizen audience. Send the last opaque cursor as after. wait=0 reads immediately. A changed cursor tells clients to fetch current authorized data. |
| GET /citizen/local and POST /citizen/local/preferences | Read notice history, read/unread counts and push configuration. Opt in or pause using enabled and a verified LGD locality. Use before for older notices. |
| GET /citizen/local/issues/{iid} and POST .../contribution | Local issue projection and the account's own observation. Edits, photo changes and withdrawals use the current revision. 404 means the account cannot access the issue. |
| POST /citizen/local/notices/{nid}, /citizen/local/read-through and /citizen/local/push | Save read/unread state, mark through a delivery ID or enroll a browser push subscription for the current session. |
| GET /officer/cases/{cid}/local and POST .../moderate | Scoped evidence, moderation and supervisor recognition. The original photo and contributed photos have dedicated protected GET routes. |
| GET /cases/{cid} and /cases/{cid}/timeline | Use the private receipt. The timeline also accepts scoped staff authorization. Inspect the work revision, individual status, source, evidence references, messages and feedback. |
| POST /staff/login | Send the provisioned staff credential in the Authorization bearer header. Use the returned session for officer routes. The staff and citizen logout endpoints invalidate their respective server sessions. |
| GET /officer/cases and /officer/command-center | Case queue and incident projection. Department and jurisdiction scope apply. |
| POST /officer/cases/{cid}/decision | Supply case revision, corrections, eligible desk and rationale. Review or reverse proposed links while retaining the original complaint. |
| POST /officer/cases/{cid}/action | Supply the current **work** revision, action and note. Assignment, progress, transfer, escalation and submission of resolution have separate prerequisites. Fetch the timeline again after a stale-revision conflict. |
| POST /cases/{cid}/evidence | Caption and optional base64 image with upload UUID. Staff resolution requires fresh eligible evidence. Evidence retrieval is case-scoped. |
| GET or POST /cases/{cid}/communications | Use the case receipt or authorized staff bearer. Private, official and community posts have separate rules. Use a request UUID for replay protection. Private audio is fetched through the protected message media route. |
| POST /cases/{cid}/feedback | Receipt owner sends repair cycle, rating, outcome and explanation. Disputing a repair requires a reason and reopens work. |
| GET /state/database | State administrator. Returns schema version, live counts, pseudonymous registrations, audit references and configuration status. |
| GET /state/database/receipt?case_id=TC-… | State administrator. Returns original complaint, pseudonymous citizen reference when linked, work items, incident IDs, departments, recent history and feedback outcomes. |
| GET /health and /ready | Connectivity and deployment readiness. Readiness checks a write transaction and the required migration. Optional providers can be unavailable while core intake is ready. |

The machine-readable reference also covers Jan Samman, performance, analytics, inspections, geography, RELAY rooms, exports, notifications and JanVaani callbacks. Provider webhooks authenticate using the documented signatures.

Use a fresh UUID and case token for each distinct grievance. Keep bearer credentials, original receipts and recovery codes out of URLs, logs and public screenshots. Responses 403 and 404 can indicate an expired session or unavailable private object. A 413 indicates an oversized upload, 422 indicates invalid data and 429 includes a retry delay. After a timeout on intake, retry with the original UUID, token and unchanged payload.
