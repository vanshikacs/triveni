# Security and access

## Pilot build

For pre-upgrade accounts, the first successful login replaces legacy wallet access with session-bound receipt grants. Existing original receipt files continue to work. Share only the TC reference during a presentation.

Citizen registration issues an offline recovery code. Account recovery consumes its digest, changes the scrypt verifier, invalidates the account sessions and returns a replacement code in one transaction. New account-derived receipt grants expire with their issuing session. Original private receipts remain bearer credentials. Staff profiles contain role, enabled state and configured scope. Provisioning credentials remain in server configuration. The state administrator's database trace returns opaque identifiers, event names and outcomes. It excludes complaint text, precise locations, media and secrets.

Uploaded photos are size-limited and re-encoded. Private web intake recordings have MIME and container checks and receipt-scoped playback. The recorder can send audio to a configured transcription provider with consent. Authentication endpoints have a separate process-local request budget. A public pilot still needs agreed retention periods for civic records, device acceptance, approved hosting, off-system audit custody and independent security review. [Readiness and evidence](docs/PILOT.md)

## Command-center release

The public VERA exercise contains fictional records and writes only to its browser session. Operational data, exports, delivery acknowledgements, source excerpts and room participation use existing server-side scope checks. The private map requests external tiles only after staff activation. An export records an audit event. CSV fields beginning with spreadsheet formula characters are escaped.

Twilio signs the configured external webhook URL and form parameters. Meta signs the original webhook body using the app secret. Channel sessions store keyed identity hashes. Treat the channel secret as a persistent credential. Incoming images are bounded, decoded and re-encoded. Media downloads accept HTTPS from known Meta delivery hosts. Browser recordings stay in memory until a user opts into provider transcription. Personal data retention, carrier identity assurance, provider terms and government authorization require deployment review.

Real SMTP delivery requires configured addresses, TLS and the public workspace origin. Keep the production recipient directory empty until the responsible departments authorize delivery. Emails contain an event and case reference. Public emergency assistance remains available through 112.

Citizens can report anonymously. A private high-entropy receipt grants access to one case. Optional pseudonymous accounts use scrypt with random salts and individually scoped receipt recovery. Linking an account requires both an authenticated session and a valid case receipt. A downloaded receipt remains a bearer credential. Citizens choose whether to save drafts or contribute to public counts.

Staff credentials stay in the server environment. The browser exchanges an entered staff credential for a hashed, expiring one-hour session. Sign-out revokes it. Rotating the original credential invalidates its sessions. Existing API clients can still present their private service credential. Central officers, reviewers, geographically scoped officers, supervisors, read-only auditors, district administrators and designated responder desks have different permissions. Production deployments need individually issued staff credentials and institution-managed identity.

A room requires a current user authorization and a separate fifteen-minute room membership. A supporting department must acknowledge the invitation for the correct incident and area. Anonymous clients cannot browse private consultations. Short-lived RTC grants are issued only on explicit media use. A revoked grant may remain usable at the RTC provider until its expiry. Public recognition, statistics and the isolated jury return limited projections. The jury worker has its own restored synthetic DB and an allowlisted process environment.

Audit writes include decision references, actor or rule source, case, request ID, previous and current decision where applicable. SQLite triggers prevent update/delete through the application connection. A database administrator with direct writable file access remains privileged. Production requirements include encrypted volumes and backups, access review, retention policy, incident response, independent evaluation, and off-system tamper-evident logs.

The ASGI service limits streamed bodies and per-client write bursts. File uploads are validated and images re-encoded. No audio or video recording is implemented. Private reports and credentials are omitted from the service-worker cache. The local proxy and Railway ingress must be configured with HTTPS and appropriate network rate controls before broad use.

Run `python -m unittest discover -s tests -v` and `python -m scripts.check_release`. Local tests exercise receipt scope, revocation, role separation, protected evidence, room access, multi-desk approvals, replay, stale revisions, immutable audit, expiry boundaries and limited recovery. These checks cover the tested prototype. [Earlier security review](docs/SECURITY_REVIEW.md)
