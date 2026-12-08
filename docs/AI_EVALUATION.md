# AI evaluation · 9 December 2026

The backend identified all **15 labelled emergencies across 50 synthetic reports**. It issued 43 department recommendations and all 43 matched an eligible expected desk. Seven reports had no recommendation. The configured OpenAI gpt-4o-mini endpoint returned HTTP 429 on the availability check. Live hybrid metrics remain unmeasured.

| Split and engine | Correct category | Emergency recall | False alarms | Correct desks / issued | Desk abstentions | Correct links / proposed | Median / p95 ms | API cost per report |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Regression, archived browser | 12/30 | 1/7 | 1 | 9/14 | 16/30 | 0/0 | 0.20 / 0.92 | $0 |
| Regression, backend rules + retrieval | 30/30 | 7/7 | 0 | 25/25 | 5/30 | 3/3 | 1.66 / 2.42 | $0 |
| Independent split, archived browser | 6/20 | 0/8 | 2 | 5/5 | 15/20 | 0/0 | 0.27 / 1.72 | $0 |
| Independent split, backend rules + retrieval | 20/20 | 8/8 | 0 | 18/18 | 2/20 | 0/0 | 1.47 / 1.68 | $0 |
| Hybrid with configured provider | Unmeasured | Unmeasured | — | — | — | — | Unmeasured | Unknown |

The regression set contains three positive duplicate pairs. The independent set contains none, so its incident-link precision and recall are undefined. The 12+1 API acceptance exercise separately tests human link decisions, evidence, privacy and retained complaint identities. Its scripted officer decisions are excluded from predictive metrics.

### Missed emergencies

| Archived browser misses | Observation the baseline missed |
|---|---|
| E-005, B-013 | Bhojpuri and English accounts of collapse or lack of response |
| E-007, B-004 | Hinglish and Awadhi reports of people trapped by rising water |
| E-011, E-027, B-003 | Flame descriptions and a current fire following an earlier drill |
| E-015, B-005, B-017 | Ongoing assault described in Bhojpuri or Roman Hindi |
| E-018, B-001, B-015 | Respiratory distress in English, Hindi or Bhojpuri |
| B-002 | A fallen electric wire and shock described in Roman Hindi |

E-008 and B-012 were routine drills. B-006 contained a Hindi word for “ahead” that matched the baseline fire substring. All three became false alarms in the archive. The current rules had zero missed labelled emergencies and zero false alarms on these two sets. Additional regression checks cover a renewed hazard after closure, smoke persisting after a fire is out, and a negated water-rise description. These small samples cannot establish field safety.

### Method and reproduction

The scorer executes the archived browser classifier and the production backend against the same observations. Category accuracy uses all cases. Routing precision counts only issued recommendations. Emergency recall counts labelled immediate-danger cases assessed P1. Timings include in-process assessment and candidate retrieval. They exclude transport, transcription, SQLite and rendering.

The original 20-case holdout spans five languages and is separate from the 150-report retrieval corpus and 30-case regression file. Its outcomes were inspected in a previous phase. This run reuses it as an independent split; fresh blinded field adjudication remains outstanding. Runtime predictions receive the observation, jurisdiction and preceding observations. Only the scorer reads expected labels.

```sh
python -m scripts.evaluate_phase2 --live --output docs/product-engine-evaluation.json
```

The report includes engine and dataset hashes, denominators, missed IDs and provider status. With a configured provider, this command makes paid requests on synthetic inputs. Set server-side `OPENAI_API_KEY` or the provider-specific `TRIVENI_LLM_API_KEY` and model. Enter actual contracted input/output token prices to obtain cost estimates. Transport fixtures verified both protocols, JSON validation, unknown fields, a lower priority proposed for a dangerous report, invented evidence, timeouts and bounded retries. Provider availability, model behavior on real speech and actual billed cost remain open. [Machine-readable results](stabilization-evaluation.json)
