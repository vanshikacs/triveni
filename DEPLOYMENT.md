# Deployment

The current Railway health check uses `/api/ready` for writable storage at schema version 18. `/api/health` remains available for connectivity. The pilot adds account recovery, private intake media, staff profile reconciliation and interrupted-analysis recovery. Back up the SQLite file consistently before an upgrade. Run the recovery drill against a separate volume before enabling real intake. [Pilot deployment and rollback](docs/PILOT.md)

## VERA and JanVaani configuration

Run `npm run build`, set `TRIVENI_SERVE_WEB=1` and start the existing FastAPI entrypoint. Keep the SQLite parent directory on the service volume. Migration 006 is additive. The disposable channel exercise database lives alongside the canonical database. Preserve a consistent SQLite backup before a service upgrade. Start a single application process for the prototype.

Check that `/api/health` returns JSON, that `/api/officer/command-center` requires a staff credential, and that `/#vera/overview` loads the exercise. Run the protected workflow against a disposable database before exercising production. A public HTTP 200 with HTML at the health URL indicates the backend route is unavailable.

Set the exact external Twilio webhook URL for signature verification and put the Meta app secret and verification token in the server environment. The optional speech adapter uses `TRIVENI_STT_API_KEY`. Optional notification settings, a telephone handoff number and an SMS sender are listed in [.env.example](.env.example). Use a provider-approved WhatsApp phone ID and the Graph API version enabled for that application. Configure providers on a test number and sandbox mailbox first.

Rollback the application image to the previous tested revision and keep the volume. Restore the pre-migration backup to a separate recovery volume if data recovery is needed. Verify the case count, receipt lookup and scoped report export before switching traffic.

The existing public URL is [TRIVENI on Railway](https://triveni-production.up.railway.app/). During this release audit the public root returned HTML, and /api/health and /api/recognition returned that same HTML. This breaks the Jan Samman frontend request. The release image builds Vite and starts FastAPI on the assigned PORT. Static files and APIs share the same service.

## Run locally

Use Node 22 and Python 3.13. Run commands from the repository root with the virtual environment active. On Windows, use npm.cmd when the shell blocks npm.ps1.

```sh
npm ci
npm run build
python -m pip install -r server/requirements.txt -c server/constraints-tested.txt
python -m server.datasets --check
python scripts/configure_demo.py
python -m server.datasets
python -m uvicorn server.main:app --host 127.0.0.1 --port 8000 --env-file .env --no-access-log
```

The local configuration enables combined web serving. For a manually managed environment set TRIVENI_SERVE_WEB=1. For a process without a dotenv loader, export the desired environment before starting it. Only an isolated synthetic instance should use `python -m server.demo`. Public jury exercises create private snapshots and require no demo staff credential in the browser.

## Release to the existing Railway service

In the production environment, select the service that owns the public domain and check its attached volume. Railway supplies `RAILWAY_VOLUME_MOUNT_PATH` when it mounts the volume. In the linked Railway CLI, `railway volume files list /` lists files relative to the volume root. In the service **Variables** tab, set `TRIVENI_DATA_DB` to the full path of the existing SQLite file. For example, a volume mounted at `/data` with `triveni.sqlite3` in its root gives `TRIVENI_DATA_DB=/data/triveni.sqlite3`. Use the mount and filename from your service. Apply the staged variable change. [Railway volumes](https://docs.railway.com/volumes)

For a first deployment with no records to recover, attach an empty volume, choose the database path above and set `TRIVENI_INITIALIZE_EMPTY_VOLUME=1` for the first boot with this release. Once `/api/health` returns JSON with `"ok": true`, remove the initialization variable and apply the change. Existing deployments open the named database on subsequent boots. The first-run option refuses a volume containing other files, including backups.

For an existing deployment, use the same service, environment, public domain and attached volume. Make a verified SQLite-consistent backup, record counts of cases/incidents/audit entries, and retain the previous deployment ID before updating. Choose the repository Dockerfile and clear any static-only start override. A normal release opens the existing, nonempty database at the configured path. Fixture seeding owns only fixture tables. Case migrations add missing objects.

Confirm a 200 HTML response for /, JSON with ok=true at /api/health, a JSON object at /api/recognition, an aggregate JSON response at /api/impact and a 403 without staff credentials at /api/officer/incidents. Open Jan Samman from a phone-width browser. Compare counts and recover an authorized pre-existing receipt after a restart. Use the private jury for smoke exercises. On failed verification restore the previous service release and configuration. Restore a backup only under separate authorization after accounting for any newer writes. [Existing backup and recovery procedure](docs/DEPLOYMENT.md)

Set distinct private staff credentials, exact allowed origins and optional provider settings through Railway variables. Backend extraction needs TRIVENI_LLM_API_KEY (or the appropriate native key) and the model. Media needs AGORA_APP_ID and AGORA_APP_CERTIFICATE. Voice agents additionally need AGORA_CUSTOMER_ID, AGORA_CUSTOMER_SECRET and AGORA_INTERPRETER_AGENT_ID. Blank optional values activate the documented fallback. [Configuration reference](.env.example)
For the synthetic three-device rehearsal, use the [dedicated launcher, HTTPS setup and preflight](docs/THREE_DEVICE.md#launch-and-access). The deployment needs the updated Python requirements and the same production frontend build as the API. Back up the volume before applying migrations 019 and 020. For a schema rollback, restore the matching pre-upgrade backup and application revision together.
