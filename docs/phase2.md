# Phase 2 intelligence and safety

TRIVENI received and persisted each test report before classification. The backend safety screen identified all seven labelled emergencies in the 30-case regression set and all eight in a new 20-case synthetic assessment. Provider credentials were absent during this run. The hybrid model results are marked unmeasured in the [machine-readable report](phase2-results.json).

## Pipeline audit

| Original behavior | Consequence | Implemented change |
|---|---|---|
| Script counts selected Hindi or English. Short substring lists concentrated on electricity and fire. | Roman Hindi and regional expressions for distress often had no matching concept. A fragment of a harmless word could also trigger urgency. | Unicode normalization, language/script cues, clause-level safety screening and a separate category classifier. The classifier combines civic vocabulary with character-trigram similarity to the 150 synthetic demo reports. Language identification is advisory. |
| The backend and browser recognized seven categories. The evaluation script joined departments after prediction. | The live path could never propose several of the seeded desks. | Server-side schema covers all 13 categories. Retrieval checks each of the 14 internal desks against the supplied LGD entity and its configured scope. A missing or ambiguous area leads to abstention. |
| A model could replace priority after the browser had assessed danger. Negated hazards and drills lacked context. | A plausible emergency could be downgraded and a routine drill could become P1. | Immediate, uncertain or conflicting danger enters human review. A model can add a concern. The server enforces the deterministic P1 floor. |
| The browser looked for nearby points in a fictional map and linked the first proposed incident in local state. | Official areas had no coordinates. Similar descriptions could refer to separate assets. | Retrieval requires the same verified location and category, a 72-hour window and shared landmark, asset and distinguishing marker. Matching evidence accompanies each proposal. An officer confirms the relationship or keeps independent incident IDs. |
| Inference preceded browser persistence. The fallback swallowed failure details, and the case counter lived in local storage. | A failed request could lose its identity. Officer decisions did not survive across devices. | SQLite receipt and submission audit commit first. Safety is screened before the response, with provider work scheduled after the receipt. Failed attempts record a reason and remain in the officer queue. |

## Operational workflow

1. Open **Report an issue** (`#report`). The HTML page includes a direct 112 telephone link before JavaScript, login or location selection. Submissions enter the prototype staff queue. [India's Emergency Response Support System](https://www.mha.gov.in/emergency-response-support-system-erss)
2. `POST /api/cases` accepts a UUID request ID, original text, location label and optional verified location ID. The client supplies a random `X-Case-Token`. The backend stores its digest. Same-key replays return the same case. Conflicting payloads return 409. Free-text locations resolve only on a unique official name.
3. The receipt is usable while the model runs. A disconnected client can refresh it or retry with `POST /api/cases/{id}/process`. A process crash leaves a durable queue item. A stale processing lease can be reclaimed after 45 seconds by the citizen or an officer. The current receipt credentials live in tab-scoped session storage.
4. Open **Command centre** (`#command`) with the officer token. Inspect original and current decisions, source excerpts, proposed incident relationships and audit history. Correct the area, category, urgency, desk or incident with a reason. Lowering an existing danger assessment requires explicit reassessment. Department inboxes show officer-reviewed assignments.
5. A second reviewer can approve the latest officer correction as a routing example. The approved record contains categorical asset cues, jurisdiction and desk. It can be read at `GET /api/officer/examples`. A newer correction supersedes an older example. Approval does not trigger training or automatically change routing rules or prompts.

The SQLite case, incident, audit and reviewed-example tables share the existing application database. The fixture seed manages only its own tables. Audit entries capture time, case, actor role, evidence reference, rule/model version, prediction, urgency, desk, uncertainty, failure status, elapsed inference time and estimated cost. Manual decisions record the previous and reviewed fields and reason. Database triggers reject audit updates and deletes. The report text and extracted evidence are stored on access-controlled cases. The audit stores references plus controlled decision fields, with contact-like strings and configured secrets redacted from staff reasons.

## Provider configuration

Use Python 3.11+ for the backend. Ordinary extraction uses the economical configured model. Uncertain and safety-critical cases go to officers. No automatic expensive-model escalation or local model download is required.

| Setting | Purpose |
|---|---|
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Default OpenAI integration. Default ordinary model is `gpt-4o-mini`. |
| `TRIVENI_LLM_BASE_URL`, `TRIVENI_LLM_API_KEY`, `TRIVENI_LLM_MODEL` | Configure a compatible provider, using its HTTPS API root (including version) and model. A custom endpoint uses its own credential. |
| `TRIVENI_LLM_FORMAT=json_object` | For compatible providers that support JSON mode only. Local schema and evidence validation still apply. |
| `TRIVENI_LLM_PROVIDER=anthropic` | Use native Messages extraction. Set `ANTHROPIC_API_KEY` or `TRIVENI_LLM_API_KEY` and an available `TRIVENI_LLM_MODEL`. |
| `TRIVENI_INPUT_USD_PER_M`, `TRIVENI_OUTPUT_USD_PER_M` | Optional model-specific prices per million tokens. Estimated costs use returned usage. Missing prices or usage produce an unknown estimate. Zero local inference cost applies to the deterministic benchmark. |
| `TRIVENI_OFFICER_TOKEN`, `TRIVENI_REVIEWER_TOKEN` | Distinct random server-side credentials of at least 24 characters. The prototype has a central officer role and independent review role. |
| `TRIVENI_DATA_DB`, `TRIVENI_SERVE_WEB=1` | SQLite path on a persistent volume and optional single-origin hosting of the built site. |

Both adapters permit at most two requests per analysis, each with a ten-second wall timeout. Invalid output, refusal, timeout and provider errors produce a labelled fallback. Schema validation checks types, category, urgency, exact evidence quotes, verified location and eligible desk membership. Citizens retain access to 112 when AI or the backend is unavailable. [OpenAI structured output documentation](https://platform.openai.com/docs/guides/structured-outputs) · [Anthropic Messages documentation](https://platform.claude.com/docs/en/api/messages/create)

## Evaluation

The production rules and adapter were fingerprinted before authoring the blind set. Its 20 reports cover four examples per language. The same implementer authored the synthetic assessment after the freeze. Independent dialect or emergency-operator adjudication remains outstanding. The regression set had already been inspected. Neither evaluated split enters runtime retrieval. The retrieval corpus is the existing demo split. No evaluation IDs, labels or case-specific overrides are supplied to the engine.

| Split and engine | Correct category | Emergencies detected | False alarms | Correct proposed desks | Routing abstentions | Median / p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Regression · original browser | 12/30 | 1/7 | 1 | 9/14 | 16/30 | 0.24 / 0.67 |
| Regression · backend rules | 30/30 | 7/7 | 0 | 25/25 | 5/30 | 1.54 / 2.62 |
| Blind · original browser | 6/20 | 0/8 | 2 | 5/5 | 15/20 | 0.38 / 0.66 |
| Blind · backend rules | 20/20 | 8/8 | 0 | 18/18 | 2/20 | 1.43 / 1.66 |

Routing precision uses issued recommendations as its denominator. An abstention is a missing desk. A false negative is a labelled emergency whose predicted urgency was below P1. The backend proposed all three true duplicate pairs in the regression set, with zero incorrect proposals. The blind set has no duplicate pairs. Timings cover in-process assessment and candidate retrieval on this machine, excluding HTTP, database I/O and browser rendering. No provider tokens were billed in either deterministic run. A configured hybrid run reports provider failures, including fallback cases, in its own row.

### Investigation of every missed emergency

| Cases missed by the original browser | What the citizen reported | Cause |
|---|---|---|
| E-005, B-013 | A Bhojpuri report of no response and an English report of an unconscious passenger | No collapse or unresponsiveness concept |
| E-007, B-004 | Rising water, an impassable exit and residents stranded on a roof or upstairs | No flood-entrapment concept in Hinglish or Awadhi |
| E-011, E-027, B-003 | Visible flames, including a present fire mentioned after a previous drill | The fire list missed Hindi and English flame terms |
| E-015, B-005, B-017 | An ongoing assault in Bhojpuri or Roman Hindi | No current interpersonal threat concept |
| E-018, B-001, B-015 | Breathing distress in English, Hindi or Bhojpuri | No respiratory-distress concept |
| B-002 | A fallen electrical wire and a shock, described in Roman Hindi | The electric hazard vocabulary missed the transliteration |

The old browser also flagged E-008 and B-012, both fire drills, and B-006, where the substring for fire occurred inside a Hindi word for “ahead”. The improved rules had zero emergency misses on these two small sets. Other dialects, spellings, negation scopes and hazards require field evaluation. The location directory covers a small subset of UP. Model adapters were exercised using controlled transport responses; provider quality, latency and prices require measurement with an actual key. Shared staff credentials and SQLite are hackathon deployment choices. A public service would need named staff accounts, jurisdiction-scoped permissions, abuse limits, retention policy and operational monitoring.
