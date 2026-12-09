# TRIVENI AI jury recording

**Open [Five jury cases](http://localhost:5176/#home).** The citizen dashboard and [staff overview](http://localhost:5176/#overview) list the water pipeline, electricity pole, pothole, waste collection and traffic collision. Choose **Citizen receipt** or **Staff case** on any row to open the same record. Staff case signs into the assigned exercise department. Both views link back to all five cases.

Open [Jan Samman](http://localhost:5176/#samman), [citizen rankings](http://localhost:5176/#samman/citizens) or [department performance](http://localhost:5176/#samman/departments) from the case list. Scores use the workspace's reviewed fictional records. The regular [citizen portal](http://localhost:5173/) and [staff sign-in](http://localhost:5173/#desk) use the operational database.

## Prepare the recording

From the project root, with the documented Python environment and frontend dependencies installed, run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install espeakng-loader==0.2.4
npm.cmd run build
.\.venv\Scripts\python.exe -m scripts.jury_showcase --workspace "$env:TEMP\triveni-jury-channels-v1" --port 5176
```

Wait for “Fictional recording workspace ready.” Generation takes roughly one to two minutes on the tested laptop. Use headphones and capture system audio. The optional eSpeak NG package generates English and Hindi speech locally. Its synthetic voice can sound mechanical. Without it, playback requires a matching installed device voice. The transcript remains available in either case. [Voice package](https://pypi.org/project/espeakng-loader/)

**Demo environment → Reset recording → Restore exercise** restores the private starting snapshot. Reset before each take. Open a second tab at the same jury address for the water desk. Each tab has its own role and shares the exercise database. Keep the recordings fictional.

## Four-minute take

| Time | Click or say | Show the result |
|---|---|---|
| 0:00–0:30 | Open **Report → Try in your language → Bhojpuri**. Read “हमनी के गाँव में तीन दिन से पानी नइखे आवत।” Choose **Start my own report**, paste the wording, select Harpalpur village, **Review the assessment** and submit. | Show the new receipt, the water assessment and the rural drinking-water desk. Keep its case ID. Under **Profile → Link my receipts**, associate it with the fictional account. |
| 0:30–0:55 | Choose **New report**. Paste “The road is broken; the water pipe leaks; the streetlight is not working.” Select Harpalpur, review, submit and open the receipt. For a shorter take, choose **Demo environment → Split tickets**. | The original report is preserved. Road, water and streetlight have independent case IDs, proposed desks and statuses. |
| 0:55–1:20 | Under **Track**, select the Bhojpuri receipt from scene 1 and **Listen to summary / शिकायत की स्थिति सुनें**. Choose हिन्दी, press **Play**, then **Pause**, **Resume** or **Stop**. | The case ID, issue, desk and current stage come from the stored case. The same player is available after registration and on complaint cards. |
| 1:20–1:55 | In the second tab choose **Water desk**, then open the scene 1 case by ID from the inbox. Select **Accept responsibility**, give a reason and **Save incident action**. Choose **Record field progress** and save. Open the selected complaint’s **Messages → Department Updates** and post “The field crew inspected the village service point.” | Show the authorized desk, severity, elapsed time, demonstration SLA and two recorded actions. The staff timeline retains the original report. |
| 1:55–2:20 | In the citizen tab open the case conversation and **Department Updates → Listen to update → Play**. Open the case pin in **Map View** from the desk tab. | The original staff message survives refresh. The reported pin belongs to this incident. With map tiles unavailable, use the coordinate and location details. |
| 2:20–2:55 | In **Water desk**, choose **Submit completed repair → Add field evidence**. Enter a fictional repair caption, save it, select the evidence and **Save incident action**. In the citizen tab reopen the same receipt under **Track → Review repair → Problem resolved → Submit feedback**. | The status moves through **Awaiting feedback** to **Verified**. Play the summary again. The completed incident leaves the active queue. **Dispute and reopen** with a reason restores active work and reverses eligibility for that repair. |
| 2:55–3:25 | Open **Samman → My Contributions**, then **Department Leaderboard**. Click **Water**, **Electricity**, **Roads** and **Sanitation**. Open a row to inspect its evidence. | At reset the fictional reporter has 66.9/100 and 48 points. Completing the prepared repair increases eligible points. The water leaders include a tie. Individual service-area scores can move only in a qualifying comparable cohort. |
| 3:25–4:00 | Select **Exercise supervisor**. In [Inspections](http://localhost:5176/#inspections), select the quarter approximately 100 days before today (2026-Q3 for the December 2026 recording) and view the recorded findings. Open [Evaluation](http://localhost:5176/#evaluation). Use [Jury exercises](http://localhost:5176/#jury) → **Twelve reports, one pipeline** for the merge scene. | Show the 12 receipts on one repair and the separate library fault, a documented inspection finding, and the evaluation’s counts and misses. Officer judgments and algorithmic suggestions are labelled separately. |

For a timed take with map coverage, use **Demo environment → Repair receipt** throughout scenes 3–7. This prepared Bhojpuri case includes a reported pin and already belongs to the fictional account. For a newly submitted receipt, add a fictional incident pin during intake to show the same map flow. The active Bhojpuri receipt and three-ticket report are distinct examples. Their shortcuts work in every recording. On a narrow phone, use **Messages → select conversation** to focus the thread. Updates poll while open. Refresh the conversation to fetch it immediately. If credentials, microphone permission, map tiles or a matching voice are unavailable, show the visible fallback. The jury launcher runs without external providers. No responder has been contacted.

## Reproduce the evidence

With the jury server running and Playwright and Microsoft Edge installed, execute the following in another terminal. This check restores the fictional recording snapshot on entry and exit.

```powershell
$env:TRIVENI_TEST_BROWSER='msedge'
.\.venv\Scripts\python.exe tests/e2e_jury_release.py
```

The check saves card screenshots under `docs/screenshots`. See the [release evidence and external dependencies](docs/JURY_RELEASE_REVIEW.md).

## Geographic intelligence and case handoff

1. Open the [citizen incident map](http://localhost:5176/#locations). The prepared water complaint shows its reported location and the straight-line distance to the fictional Harpalpur water office. Select another incident in the list, adjust the heatmap or search the office directory. The **My complaints** filter limits the map to saved receipts.
2. For district operations, choose **Demo environment → Exercise supervisor → Incident Map**. Select Lucknow, load the street map, and switch between Incidents, Heatmap and Departments.
3. Select **Demo environment → Water desk**. Open **Department PDF and delivery history**, then **Download PDF**. The file contains that complaint and its department assignment. Use the bell to read or acknowledge the desk notification.
4. Open the department leaderboard and select **All** to see category champions and their assessed workload. Choose a single category to inspect comparable teams.

For a fresh intake, use **Home → Report an Issue**. Select the communication language, enter the report, review the assessment, and answer or skip the clarification. Confirm registration to obtain the receipt.
