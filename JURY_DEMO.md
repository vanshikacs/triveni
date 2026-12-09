# TRIVENI AI jury recording

Open the **five jury cases** on Home. Each row opens a citizen receipt or signs into its assigned exercise department. Use two tabs to show the same case from both sides. Staff updates, citizen feedback, documents, rankings and the map all read the same fictional database.

[Local jury workspace](http://localhost:5188/#home) · [Hosted jury workspace after release](https://triveni-production.up.railway.app/jury-workspace/#home) · [Ordinary portal and JanVaani](https://triveni-production.up.railway.app/#messages)

| Showcase | Receipt ID | Evidence to show |
|---|---|---|
| Broken water pipeline | TC-0794d2c29a3c5d8788312dfce5e58878 | Twelve independent receipts share one in-progress urban repair. The library fault has a separate incident. |
| Damaged electricity pole | TC-efe0e81468a75bbba199bf519361194e | Original Awadhi report, possible electrical danger, clarification request and direct access to 112. |
| Dangerous pothole | TC-05ca75e7647a59838a2ea9e18a199bfb | Bhojpuri report, inspectable photo, overdue repair event and supervisor escalation. |
| Uncollected residential waste | TC-40c4434f5546537a892a9d2ddf375ddf | A previous clearance at the same site, a fresh repair, citizen confirmation, and a reviewed contribution. |
| Collision obstructing traffic | TC-66f8a8a63c7d5b9e9d3a5bf9a94162fd | P1, police lead, acknowledged medical consultation, reported pin and open supporting work. |

The photo illustrates the fictional road complaint. Uncl3dad released it into the public domain. Map distances are straight-line estimates between the reported pin and exercise offices. [Photo source](https://commons.wikimedia.org/wiki/File:Pothole_Big.jpg)

## Record a four-minute take

| Time | Navigation and action |
|---|---|
| 0:00–0:25 | In the jury citizen tab open **Report an Issue**. Type or speak the Awadhi report “खंभा टेढ़ होइ गवा, तार लटकत है। चिनगारी है कि नाहीं पता नाहीं।” Select Lucknow Municipal Corporation. Microphone support depends on the device. |
| 0:25–0:45 | Select **Review the assessment**. Read the follow-up if requested and answer only what the witness knows. Show the safety recommendation, department, and registration receipt. For a stored clarification open **Home → Damaged electricity pole → Citizen receipt**. |
| 0:45–1:05 | **Home → Broken water pipeline → Citizen receipt**. Show the report and independent receipt count. |
| 1:05–1:25 | In the staff tab choose the same row → **Staff case**. Open **Linked citizen case** to show the 12 distinct receipts and one incident ID. |
| 1:25–1:50 | Choose **Record field progress**, enter “Replacement joint received for inspection” and **Save incident action**. Open the citizen receipt again and show the new timeline entry. |
| 1:50–2:10 | Show the in-app notice. For the phone segment, use a separately consented **ordinary website receipt** linked to the live Sandbox. A real desk update on that receipt must precede the handset recording. Until the tester receives it, label this step “handset receipt pending”. |
| 2:10–2:30 | In the water staff case expand **Department PDF and delivery history**, then **Download PDF**. Show the case, linked count, SLA, timeline, progress and next action. |
| 2:30–3:05 | Open the **collision → Staff case** and **Supporting departments and handovers**. Switch to **Demo environment → Medical desk** to inspect the accepted consultation. Use **Exercise supervisor → Incident Map → Load OpenStreetMap** and toggle **Incidents / Heatmap / Departments**. |
| 3:05–3:35 | On Home open **Jan Samman**, **Citizen rankings** and **Department performance**. Select **Lucknow** and **All**, then Water, Electricity, Roads and Sanitation. Expand a ranked unit to see underlying outcomes, SLA and feedback. |
| 3:35–4:15 | **Exercise supervisor → Inspections**. Select the quarter about 100 days before recording for the stored recurrence finding and follow-up. Show the road photo and overdue event, then the sanitation receipt’s verified repair, citizen feedback and audited contribution. |

**Demo environment → Reset recording** restores only the fictional snapshot. Baseline times are relative to the first seed. Keep the workspace for persistence. For a later event use a new dedicated local folder if a new reporting period is required. On supported devices the receipt and official messages offer spoken playback. The visible transcript is available during microphone, audio or network outages.

## Release and initialize

The local workspace is already available at port 5188 for this presentation. To start it again after stopping the server, run the following from the repo root in PowerShell. The first seed may take a few minutes. On subsequent launches the same directory preserves officer changes.

```powershell
npm.cmd run build
.\.venv\Scripts\python.exe -m scripts.jury_showcase --workspace "$env:TEMP\triveni-jury-final-v2.1" --seed-only
.\.venv\Scripts\python.exe -m scripts.jury_showcase --workspace "$env:TEMP\triveni-jury-final-v2.1" --port 5188
```

For Railway, generate a presenter password with the command below. It writes it to your clipboard. Save it in your password manager. In **production → triveni → Variables**, add the single new service variable `TRIVENI_JURY_ACCESS_TOKEN` with that value. The browser login at `/jury-workspace/` uses username `jury` and this password. Normal staff still use their assigned credential at `/#desk`.

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(36))" | Set-Clipboard
git add -u
git add -- data/jury-road-sample.jpg server/jury_host.py src/lib/workspace.ts tests/check_hosted_jury.py
git diff --cached --stat
git commit -m "Connect the five jury cases to the hosted citizen and staff workflows"
git push -u origin HEAD:release/triveni-integrated-20261208
```

Merge this branch into `main` using the project pull request. In Railway deploy that merged revision and apply the pending variable. The application initializes its jury database automatically on startup beside `TRIVENI_DATA_DB`, in `<database filename>.jury-workspace-v2/`. Its separate worker has no provider credentials. Existing volume settings and the operational database path are used as configured. A retry during first seed can briefly show a starting message. [Open the GitHub comparison](https://github.com/vanshikacs/triveni/compare/main...release/triveni-integrated-20261208)

```powershell
Invoke-RestMethod 'https://triveni-production.up.railway.app/api/health' | Select-Object ok,jury_available
Invoke-RestMethod 'https://triveni-production.up.railway.app/api/janvaani/twilio/status' | Select-Object mode
```

Expect `ok=True`, `jury_available=True` and `mode=sandbox`. Open the hosted jury link, enter the presenter credential, then open a citizen receipt and its staff case.

## Delivery evidence

For the optional live phone recording, have the tester join the deployed Twilio Sandbox, create a website complaint in the ordinary portal, use the link action on that private receipt and enable updates. A signed inbound message establishes the sender binding. Use the original receipt to view consent and delivery history. Record the actual handset when it arrives. The Sandbox requires a joined sender inside the open 24-hour window. Website notices remain accessible when outbound delivery is unavailable. The fictional workspace has no external delivery credentials.

For the authorized email check, configure Railway service variables `TRIVENI_SMTP_HOST`, `TRIVENI_SMTP_PORT` (usually 587 with STARTTLS), `TRIVENI_SMTP_FROM`, `TRIVENI_SMTP_USER` and `TRIVENI_SMTP_PASSWORD` if login is required, and `TRIVENI_SMTP_SANDBOX_TO` for the team-controlled inbox. Set `TRIVENI_GOV_EMAIL_AUTHORIZED=0` for this check. The HTTPS public origin is `https://triveni-production.up.railway.app`. The test inbox receives a privacy-minimized PDF. The authenticated primary desk can download the full report. SMTP acceptance, provider confirmation and a human observing an inbox are separate delivery states.

## Automated checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
$env:TRIVENI_TEST_BROWSER='msedge'
.\.venv\Scripts\python.exe tests/check_showcase_channels.py --port 5188 --browser
.\.venv\Scripts\python.exe tests/check_hosted_jury.py --browser
```

The first browser check expects the initial five case states. The hosted check uses fresh temporary files and restarts its own service. Both run without contacting a real phone or inbox.
