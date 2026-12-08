# Deployment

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

Use the existing service, environment, public domain and attached volume. Identify the current volume mount and exact SQLite filename in Railway. Make a verified SQLite-consistent backup, record counts of cases/incidents/audit entries, and retain the previous deployment ID before updating. Set TRIVENI_DATA_DB to that existing file, choose the repository Dockerfile and clear any static-only start override. The entrypoint requires a nonempty database on the mounted volume. Fixture seeding owns only fixture tables. Case migrations add missing objects. A missing or different volume must be investigated before startup.

Confirm a 200 HTML response for /, JSON with ok=true at /api/health, a JSON object at /api/recognition, an aggregate JSON response at /api/impact and a 403 without staff credentials at /api/officer/incidents. Open Jan Samman from a phone-width browser. Compare counts and recover an authorized pre-existing receipt after a restart. Use the private jury for smoke exercises. On failed verification restore the previous service release and configuration. Restore a backup only under separate authorization after accounting for any newer writes. [Existing backup and recovery procedure](docs/DEPLOYMENT.md)

Set distinct private staff credentials, exact allowed origins and optional provider settings through Railway variables. Backend extraction needs TRIVENI_LLM_API_KEY (or the appropriate native key) and the model. Media needs AGORA_APP_ID and AGORA_APP_CERTIFICATE. Voice agents additionally need AGORA_CUSTOMER_ID, AGORA_CUSTOMER_SECRET and AGORA_INTERPRETER_AGENT_ID. Blank optional values activate the documented fallback. [Configuration reference](.env.example)
