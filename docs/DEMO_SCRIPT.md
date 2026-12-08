# Hackathon demonstration

Open the [citizen portal](http://localhost:8000/), [department workspace](http://localhost:8000/#desk) and [state command centre](http://localhost:8000/#state) in separate tabs. Use the local water desk for repair actions and the reviewer for recognition and statewide totals. Keep credentials and exported receipts off the projector. Use synthetic reports throughout.

| Time | Presenter action | What the evaluator can verify |
|---|---|---|
| 0:00 | On mobile, tap **Type issue** or use **Speak to TRIVENI** in a supported browser. Enter “पानी की पाइप फटी है, नल में पानी नहीं आ रहा।” Choose Lucknow municipal corporation. Add a synthetic field photo or written evidence and submit | The case ID comes from a committed SQLite record. The assessment gives an issue, urgency, department or clarification. Without a key the receipt says **Limited rules fallback** |
| 0:45 | Open **Track**, show the original text, export the private receipt if needed, and refresh | The same case and evidence return. A lost network acknowledgment can be retried with the same submission key |
| 1:10 | In Department, open the seeded blue-gate pipe incident and inspect the linked-case selector. Then find the library pipe | Twelve independent citizen receipts share one incident. The thirteenth seeded receipt has a separate incident. The new intake is a separate example until a human verifies a link |
| 1:45 | Select the new report. Open **Correct classification or routing**, review the original recommendation and record an evidence-backed urgency or routing correction with a reason. Return to its department | The original assessment remains available. The audit shows the operator, old and new decision, and reason |
| 2:15 | Accept responsibility, name a crew, add progress and select **Submit completed repair**. Save fresh field evidence and choose it as completion evidence. Save the action | The incident has one owner. The citizen sees progress and the submitted repair. The staff workflow requires supporting completion evidence |
| 3:00 | In Track, refresh and confirm the individual repair with a rating. As reviewer approve the citizen evidence that helped locate the fault | A verified repair appears in analytics. The citizen sees five demonstration points. Refreshing preserves the award. A duplicate award is rejected |
| 3:35 | Dispute the confirmed repair with a brief explanation, then refresh state totals, performance and audit | The repair reopens, the verified total changes, the score reflects the feedback and the audit preserves both actions |
| 4:05 | Start a new report with “बाज़ार में आग लगी है और धुआँ उठ रहा है।” Inspect the P1 brief and the always-available 112 link. Leave the phone link unactivated | VERA shows reported indicators, suggested human review desks or central review, and the original location. No responder has been contacted by TRIVENI |
| 4:35 | In the emergency citizen timeline submit an update. In RELAY open the same case, add an attributed interpretation and approve the brief as staff | The original message, interpretation and approval persist. RELAY labels the text channel and live calling availability |
| 5:00 | Show the model failure entry and the rules fallback on the receipt. Use **Retry analysis** on an unreviewed fallback case | The case keeps its ID. Retry records a new attempt. An officer can classify and route manually |

### Repeatable acceptance run

```sh
npm run build
python -m unittest discover -s tests -p test_operations.py -v
python tests/e2e_phase2.py
python tests/e2e_operations.py
python tests/e2e_responsive.py
python tests/e2e_device.py
```

Use an installed Playwright Chromium browser or set TRIVENI_TEST_BROWSER to msedge on the test host. The API acceptance test seeds the actual 12+1 sequence twice in a disposable database, verifies link evidence, assigns one crew, records confirmation from all twelve receipts, awards one verified contribution, disputes a repair and separates an incorrect link while retaining history. It finishes with an emergency and a reviewed RELAY update. The browser suites separately drive the built citizen and staff screens. The [setup and rollback guide](DEPLOYMENT.md) lists the seed commands. The [legacy walkthrough](../DEMO_SCRIPT.md) is a separate fictional presentation.
