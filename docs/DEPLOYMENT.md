# Deployment and rollback

The verified target is a **single FastAPI process serving the built site and a SQLite database on persistent local disk**. The test runner restarted the process on the same file and recovered the case, staff access and counts. It also opened an independent SQLite backup with a fresh process and verified the receipt and audit. A cloud provider, volume, DNS name and government hosting approval have yet to be selected.

## Build and initialize

Run from the release root with Node 22.20 and Python 3.13 or a compatible tested environment. Activate a new virtual environment created with `python -m venv .venv`. Keep the repository's lockfile, data directory, Python modules and SQL migrations together.

```sh
npm ci
npm run build
python -m pip install -r server/requirements.txt -c server/constraints-tested.txt
python -m server.datasets --check
```

For an isolated hackathon demo, `python scripts/configure_demo.py` creates a private local environment and missing demo credentials. For a hosted instance, supply the settings through its secret manager. The complete reference is [.env.example](../.env.example).

| Setting | Value or purpose |
|---|---|
| TRIVENI_DATA_DB | Absolute file path on durable writable storage. Its parent must exist for fixture seeding. Allocate enough space for the DB, WAL, SHM and backups |
| TRIVENI_SERVE_WEB | Set to 1 to serve dist and /api on one origin |
| ALLOWED_ORIGINS, VITE_TRIVENI_API | Use the deployment's exact frontend origin when split. Same-origin uses /api. VITE variables are public at build time |
| TRIVENI_OFFICER_TOKEN, TRIVENI_REVIEWER_TOKEN | Distinct random secrets, each at least 24 characters. Central and state roles are separate |
| TRIVENI_DESK_ACCOUNTS | Private JSON keyed by officer alias, with department, token and optional exact LGD location_ids array |
| TRIVENI_LLM_PROVIDER, TRIVENI_LLM_API_KEY, TRIVENI_LLM_MODEL | Provider protocol, server-side key and chosen model. Default OpenAI endpoint also accepts OPENAI_API_KEY and OPENAI_MODEL. Native Anthropic accepts ANTHROPIC_API_KEY with an explicit model |
| TRIVENI_LLM_BASE_URL, TRIVENI_LLM_FORMAT | Optional approved provider URL and structured format. Custom endpoints require their own credential |
| TRIVENI_LLM_REVIEW_MODEL and token prices | Optional second model for invalid outputs. Configure TRIVENI_INPUT_USD_PER_M / OUTPUT_USD_PER_M and the corresponding TRIVENI_REVIEW_ rates for estimates |
| TRIVENI_DEMO_MODE, TRIVENI_DEMO_SECRET | Enable only for the synthetic exercise, with an independent secret of at least 32 characters. Preserve it to reproduce the same private demo receipts |
| TRIVENI_DEMO_REPAIR_HOURS | Demonstration repair target in elapsed hours, default 72 |

```sh
python -m server.datasets
# Only for a synthetic demo instance
python -m server.demo
python -m uvicorn server.main:app --host 127.0.0.1 --port 8000 --env-file .env --no-access-log
```

The fixture CLI reads the private .env and respects process-level overrides. Explicit --db takes precedence. Repeated fixture seeds update their own tables transactionally. Startup initializes operational tables, indexes and participant evidence shares. Re-running the demo preserves existing case IDs. The missing-model configuration exercises manual review at zero API cost.

On a VM, mount a persistent local/block volume at the configured DB path, restrict its directory to the service account and put an HTTPS reverse proxy in front of Uvicorn. Use the platform's process supervisor. An ephemeral container root, static host or serverless function filesystem cannot meet this SQLite persistence requirement. A future host must pass volume remount, instance replacement and restore drills before accepting live reports.

### Release checks

1. Query /api/health and open /, /manifest.webmanifest, /sw.js and a protected route. A 503 removes the instance from service. “Provider configured” describes credentials only.
2. In a separate test instance submit a report, retrieve its receipt, restart, sign back into a desk and check the same incident and audit. Verify the presentation instance uses its intended external volume.
3. Build once and promote the same dist, application, constraints and migrations. Keep older release assets available through active PWA sessions or use maintenance mode during cutover.

### Backup and rollback

1. Drain incoming writes during cutover. Retain the old application, built assets, schema version and secret-manager references. Protect case receipts and logs as private records.
2. Use SQLite's online backup API or the SQLite shell's .backup on the live DB. Copying only the main file during WAL activity can omit committed work. Encrypt and retain a dated backup in a different failure domain.
3. Restore into a **new** file. Run PRAGMA integrity_check, start the matching release on a spare port, verify a known private receipt, state totals and audit, then switch the service path. Keep the prior database intact.
4. Prefer reverting application code against a tested compatible schema when new complaints arrived after cutover. Restoring a pre-cutover snapshot requires reconciling later receipts and evidence first. Record the recovery window and operator decision.
5. Re-run the health and receipt checks after cutover. The local automated restart and restore drill is `python -m scripts.check_capacity`.

### Statewide expansion

Move intake, events and ownership to a replicated transactional database. Use a transactional outbox and a durable work queue for idempotent classification, bounded retries and a visible dead-letter queue. Scale stateless API and model workers independently. Keep the synchronous emergency screen and direct 112 link available under load. Put private media in encrypted object storage with short-lived scoped access. Cache only public configuration and aggregated metrics with appropriate scopes. Precompute desk statistics, index membership and audit predicates, paginate register queries and enforce provider quotas. Set recovery, audit, latency and workload targets with operators, then test sustained, regional and failure workloads on approved infrastructure. The local 100-request wave establishes no statewide capacity guarantee.
