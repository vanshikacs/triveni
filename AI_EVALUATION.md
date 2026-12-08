# AI evaluation · 8 December 2026

## Verification and operational ranking

Open **More workspaces → AI evaluation** to see frozen regression and blind assessment results alongside the analyst's scoped verification queue. Confirmed invalid cases form the positive class. The dashboard derives TP, FP, TN and FN from review signals versus the latest authorized adjudication. Appealed and inconclusive cases do not enter the denominator. Accuracy, precision, recall, F1 and false-positive rate show insufficient labels for undefined ratios. These operational counts describe the reviewed subset and carry selection bias.

Signals include repeated promotional links, conflicting reported positions and the same sanitized photograph across different incidents. They request human verification. They do not establish fraud. The appeal test records a flagged report, a citizen challenge and a genuine-case correction. A deterministic demonstration priority score uses the urgency band, first-review deadline, linked reports and escalation. Confidence remains uncalibrated. Scores are not predicted arrival times.

The production intake API’s limited fallback classified 30/30 regression and 20/20 independent cases correctly. It raised P1 for all 7 and 8 annotated emergencies respectively. Its language detector correctly identified only 2 of the 10 Awadhi reports. Language identification, field transcription and emergency recognition require separate field validation before operational reliance.

| Path and dataset | Category | Emergency recall | False positives | Correct issued routes | Abstained |
|---|---:|---:|---:|---:|---:|
| Archived browser, regression | 12/30 | 1/7 | 1 | 9/14 | 16 |
| Backend fallback, regression | 30/30 | 7/7 | 0 | 25/25 | 5 |
| Archived browser, independent | 6/20 | 0/8 | 2 | 5/5 | 15 |
| Backend fallback, independent | 20/20 | 8/8 | 0 | 18/18 | 2 |
| Live LLM | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured |

Across all 50 reports, 43 received a correct desk recommendation, 7 abstained, and all 50 entered human review. The urgency band matched the label on 49/50. The returned location matched all 50 supplied location inputs and all 50 outputs contained grounded evidence. The labels lack independently adjudicated counts of injured or affected people. A quoted clause is evidence for staff, not a validated medical or numerical determination.

| Annotated language | Regression language ID | Independent language ID | Category across both |
|---|---:|---:|---:|
| Hindi | 6/6 | 4/4 | 10/10 |
| English | 6/6 | 4/4 | 10/10 |
| Hinglish | 6/6 | 4/4 | 10/10 |
| Awadhi | 1/6 | 1/4 | 10/10 |
| Bhojpuri | 5/6 | 3/4 | 10/10 |

The archived rules missed descriptions of collapse, rising water, fire, assault, breathing distress and electrocution. Multilingual and Romanized forms, negation and time context were material. The case-by-case investigation lists all 14 archived misses. The frozen 30-case regression and 20-case independent set were created in earlier phases. Both have now been inspected. Neither was added to model training or the retrieval corpus. [Missed emergency review](docs/AI_EVALUATION.md)

The duplicate benchmark proposed the three positive regression pairs with no false positive proposals. The independent set has no positive pairs, so duplicate recall there is undefined. The 12+1 application exercise verifies a separate human decision, one work item for twelve retained cases, and a different pipe kept separate. Predictive linking and officer-confirmed association have different denominators.

The local HTTP path measured 83.06 ms median and 111.25 ms p95 for regression intake plus receipt retrieval, and 87.03 ms median and 103.06 ms p95 on the independent set. Its protected officer queue also returned all three expected candidate pairs and made zero false merges. The endpoint run submitted reports in sequence using current receipt timestamps. The separate engine benchmark replayed the original observation timestamps.

## Reproduce

```sh
python -m scripts.evaluate_phase2 --output docs/product-engine-evaluation.json
python -m scripts.evaluate_api --output docs/product-api-evaluation.json
python -m unittest discover -s tests -v
```

The first command evaluates the archived browser implementation and Python rules using source observation times. The second posts each report to the real ASGI application, waits for receipt processing and retrieves the persisted decision under its owner receipt. It uses isolated disk databases and excludes WAN, speech and rendering time. Read p50/p95, per-language emergency denominators, per-case fallback and exact input hashes from its outputs. Model fees measured $0 for these runs. A paid run requires TRIVENI_LLM_API_KEY and a configured model, then the same commands with --live and distinct output filenames. Provider contract tests use controlled responses and are not live accuracy measurements. [API measurements](docs/product-api-evaluation.json) · [Engine measurements](docs/product-engine-evaluation.json)
