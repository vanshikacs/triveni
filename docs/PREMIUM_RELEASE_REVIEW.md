# TRIVENI AI local release review

**8 December 2026 · Team SheCodes**

Local checkpoint `checkpoint/before-premium-5be2e89`. Start the six-step demonstration from **Bhojpuri report to verified repair**. [Jury walkthrough](http://localhost:5173/#jury) · [Citizen intake](http://localhost:5173/#report) · [Staff overview](http://localhost:5173/#overview)

## Verified product changes

| Journey | Evidence |
|---|---|
| Report and review | Hindi, English, Hinglish, Awadhi and Bhojpuri water-supply examples reached the shared backend. Each returned the expected language, water category and rural desk at the selected village. Previewing all five created zero cases. Confirming a real intake reused its assessment and returned one durable receipt across retries. |
| Regional jury walkthrough | A Bhojpuri report reached the rural desk. The fictional officer acknowledged it, asked about the tap, received the citizen’s private clarification and sent a progress update. Field proof and citizen confirmation closed the repair. The reviewer awarded evidence points and assessed contribution quality. Two separate water incidents produced one quarterly inspection candidate. One reviewed contribution correctly left the citizen unranked. |
| Department operations | The existing role-based shell retains the queue, response planning, shared map, scoped conversations, audit and reports. The overview now exposes overdue first reviews, verified outcomes and recent updates. Department performance, quarterly inspections and AI evaluation open from analytics. |
| Linked cases and corrections | Twelve synthetic reports retained individual receipts and shared one repair. The thirteenth remained separate. Split tickets kept independent work. An emergency appeared on the scoped map and queue. Verified closure removed the active pin. Reopening restored it. Corrections and approved feedback retained the original recommendation. |
| Eligibility and privacy | Two independently reviewed, currently confirmed civic incidents qualify a citizen for ranking. Average quality determines rank. The tests placed two highly useful reports above three lower-rated reports. Publication consent, withdrawal, private rank, ties, date filters, reopenings, verified corrections and isolated authorized case access are covered by the API and browser suites. |
| Persistence | The local database migrated from schema 8 to 9 and retained all 15 existing cases. SQLite integrity check returned `ok` and the foreign-key check found zero violations. The staffed overview and regional draft preview returned JSON through the frontend origin. |

## Demonstration scoring

**Citizen quality** uses a reviewer’s 0–4 ratings for usefulness (40%), accuracy and evidence (25%), constructive assistance (20%) and responsible participation (15%). Scores use distinct verified incidents. Recognition points remain separately itemized. Quality ranks include eligible private participants in the denominator. Only opted-in display names appear publicly. A mere verification flag preserves an earned rank. A confirmed invalid finding can suspend eligibility and a reviewed appeal can restore it.

**Department performance** combines sustained verified repairs (30%), first-review SLA compliance (25%), efficiency relative to comparable turnaround (20%), citizen feedback (15%) and reopening frequency (10%). Reopening is a measurable proxy for recurrence. The data cannot establish whether every recurrence was avoidable. Publication starts at five comparable incidents. An overall score also needs five verified repairs, five rated outcomes and five assessable deadlines. Ranks require at least two scored units of the same LGD area type, category, severity, complexity and workload band. The tests kept the municipal unit out of rural rankings. Trends need at least five observations in each half-period. Weight overrides are documented in [.env.example](../.env.example).

## Responsible AI results

| Existing synthetic set | Browser category accuracy | Backend category accuracy | Browser emergencies found | Backend emergencies found | Correct backend suggestions | Backend route abstentions |
|---|---:|---:|---:|---:|---:|---:|
| Regression | 12/30 | 30/30 | 1/7 | 7/7 | 25/25 | 5 |
| Previously held out | 6/20 | 20/20 | 0/8 | 8/8 | 18/18 | 2 |

The deterministic backend had zero emergency false positives across these 50 cases. It found all three positive duplicate pairs in regression. The second set contains zero positive duplicate pairs. One regression severity prediction was medium where the label was low. Auto-splitting found **1 of 3** eligible multi-issue reports. The officer split workflow covers missed issues. Synthetic integrity signals flagged **2 of 3** labelled review cases. Only a human adjudication can establish misuse. These are small, previously inspected samples. The language examples verify text processing. Regional speech recognition and accuracy in field use still need native-speaker and provider testing. Per-class matrices, per-language results, performance timings and fixture hashes are in the [evaluation artifact](product-engine-evaluation.json).

## Reproduce the checks

Run from the project root with the existing project dependencies. Browser tests use temporary databases and exercise the compiled site. The legacy visual walkthrough uses the running localhost with screenshots in a temporary directory.

```powershell
python -m server.datasets --check
python -m scripts.evaluate_phase2 --output docs/product-engine-evaluation.json
npm.cmd run build
npm.cmd run lint
python -m scripts.check_release
python -m unittest discover -s tests -p 'test_*.py' -q
$env:TRIVENI_TEST_BROWSER='msedge'
$env:PYTHONUTF8='1'
foreach ($suite in 'phase2','operations','product','accident','vera','consolidation','responsive','device','premium') {
    python "tests/e2e_$suite.py"
    if ($LASTEXITCODE) { throw "Browser check failed in $suite" }
}
$env:SHOTS=Join-Path $env:TEMP 'triveni-premium-review'
python tests/e2e_demo.py http://localhost:5173/
```

## Release decision

The production frontend build, 43 backend tests and ten browser suites passed. The release scanner checked 85 built files for configured secrets. The installability and offline tests covered Chromium, seven viewport widths from 320 to 1440 px, permission denial, durable retries and private-cache isolation. The lazy-loaded video SDK remains about 431 kB gzipped. Lint completed with 42 warnings and zero errors.

The existing Railway domain returned frontend HTML at `/api/health`. The equivalent localhost request returned `application/json` with `ok: true`. Keep the current release local until the Railway service that owns this domain and its persistent database volume are confirmed. Docker’s web build now includes the imported evaluation artifact. Docker was unavailable here, so a container build remains outstanding. No deployment was initiated.

Live model evaluation requires the server-side `TRIVENI_LLM_API_KEY`, configured model and provider. The benchmark recorded `missing_credentials`. The local tests used the labelled rules fallback, synthetic media/provider fixtures and real database transactions. External speech, WhatsApp, telephone, SMTP, routing, and RTC require their authorized provider configurations and independent delivery checks. This review establishes local behavior and leaves statewide capacity and real emergency-service integration unverified. [Deployment settings](DEPLOYMENT.md)
