# Internal defensive review · 8 December 2026

The review covered the local FastAPI routes, React build, service worker, SQLite schema, provider adapters and installed runtime dependencies. Acceptance tests used synthetic records and isolated databases. Government systems, dispatch services and live AI accounts were outside the test environment.

| Control | Evidence | Result |
|---|---|---|
| Staff and citizen access | Anonymous/invalid staff credentials, unrelated receipt, reviewer-only state/awards and scoped case access exercised through HTTP | Protected routes denied access. Case tokens are stored as digests. Staff sessions require backend validation |
| Department and geographic boundaries | Transfer test removed the prior desk's access. Two villages sharing a department were tested with a single-area account | Case reads, inbox and audit search respected the configured LGD scope. Legacy desk accounts cover the whole configured desk |
| Private evidence and history | Private photo, invalid image, completed repair and post-resolution split tests | Only the owner or authorized staff can read private images. Explicit completion evidence goes to the repair participants and remains in their histories after a split |
| Data access and query construction | Inspected parameter binding, receipt checks and query builders; a report containing an apostrophe and angle brackets round-tripped | Request values use SQL parameters. Dynamic SQL identifiers are limited to internal fixture tables and generated placeholder counts |
| Browser rendering | Checked JSX, offline page and worker for raw HTML or script evaluation of submitted text | Text renders through React or form values. No raw HTML injection sinks found in reviewed sources. External maps require an explicit action |
| Attachment boundaries | Invalid bytes rejected, supported image decoded/re-encoded and served as JPEG with nosniff; oversized request rejected | 2 MiB decoded size, 8 megapixels, single frame, 24 evidence items per case. The server strips image metadata |
| Secrets and disclosure | Git exclusion check and scan of 66 built files for configured private values. Invalid request returned a generic 422. Database outage returned a generic 503 | No configured credential appeared in the scanned build. Application validation errors omit raw request inputs |
| Model input and cost controls | Controlled transport tests verified separate system/user messages, rejected extra fields and invented evidence, and enforced the local P1 floor | At most two calls per assessment, bounded wall time, optional review model only after invalid output. Live provider resistance and billing unmeasured |
| Rate limit and caching | Tested single-client admission limit, body-size limit, 429 recovery path for reads, no-store API responses and static-only service worker cache | A capped write window protects the demo process. Private cases and photos stay out of the PWA cache |
| Durable audit | API method checks, SQLite update/delete triggers, correction history, database restore and participant visibility | Business changes and audit records share a transaction. File-level database administrators remain trusted |
| Dependencies | npm advisory check against the lockfile. Exact installed server dependency closure checked against PyPI release metadata | npm reported zero advisories across 132 dependencies. PyPI initially flagged Pillow, certifi, idna and python-dotenv. After updating the project environment, all 24 runtime packages returned zero active advisories |

The tested patched versions are Pillow 13.0.0, certifi 2026.11.20, idna 3.21 and python-dotenv 1.2.4. The development virtual environment inherits unrelated host packages, including an older Streamlit with an incompatible Pillow restriction. TRIVENI does not import Streamlit. The deployment instructions use a clean virtual environment.

```sh
npm audit
python -m scripts.check_release
python -m scripts.audit_runtime
python -m unittest discover -s tests -v
```

Install the QA-only `packaging` library for the PyPI checker. Advisory results are time-dependent. A fresh review is required for a new release. This internal review provides no government certification.

Before accepting real citizen data, provision named staff identities, MFA, credential revocation, encrypted storage and backups, retention/deletion policy and monitored export access. Receipt possession currently grants access. SQLite host access can bypass application controls. The per-process limiter and model retry ceiling do not enforce a statewide spending budget. Any provider transmission of real complaint text requires an approved data-processing agreement.
