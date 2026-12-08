// Evaluate the browser's actual rules on held-out texts. Only previous predictions enter retrieval.
import { readFile } from 'node:fs/promises';
import { createServer } from 'vite';

const read = name => readFile(new URL(`../data/${name}`, import.meta.url), 'utf8');
const [lines, lgdText, directoryText] = await Promise.all([
  read('evaluation.jsonl'), read('lgd_up.json'), read('department_directory.json'),
]);
const rows = lines.trim().split('\n').map(line => JSON.parse(line));
const locations = new Map(JSON.parse(lgdText).entities.map(place => [place.id, place]));
const directory = JSON.parse(directoryText);
const api = process.argv.includes('--api') ? (process.env.TRIVENI_EVAL_API || 'http://127.0.0.1:8000/api') : null;
const vite = await createServer({ appType: 'custom', server: { middlewareMode: true, hmr: false } });
try {
  const { analyzeComplaint, validateLlmExtraction } = await vite.ssrLoadModule('/src/lib/pipeline.ts');
  const state = { complaints: [], incidents: [], cases: [], activity: [] };
  const predictions = [];
  for (const { id, text, location_id, reported_at } of rows) {
    const locationText = locations.get(location_id)?.name ?? '';
    const createdAt = Date.parse(reported_at);
    const start = performance.now();
    // Fixture language, event history, incident IDs and annotations are excluded.
    const rules = analyzeComplaint({ id, text, locationText, createdAt }, state);
    let category = rules.issue_category;
    let priority = rules.urgency;
    if (api) {
      const res = await fetch(`${api}/analyze`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, location: locationText }), signal: AbortSignal.timeout(20000) });
      if (!res.ok) throw new Error(`Configured extraction returned HTTP ${res.status}; benchmark stopped at ${id}`);
      const model = validateLlmExtraction(await res.json());
      if (!model) throw new Error(`Invalid model extraction at ${id}`);
      category = model.issue_category;
      priority = model.urgency;
    }
    const desk = category !== 'other' && directory.departments.find(d => d.issue_categories.includes(category)
      && d.jurisdictions.some(j => directory.jurisdictions[j].includes(location_id)));
    const related = rules.potential_related_incidents[0];
    const group = related?.incidentId ?? `prediction-${id}`;
    const links = state.complaints.filter(c => c.incidentId === group).map(c => c.id);
    predictions.push({ id, category, priority, department: desk?.id ?? null, links, ms: performance.now() - start });
    state.complaints.push({ id, text, category, createdAt, placeId: rules.location.placeId ?? '', incidentId: group });
  }

  const expected = new Map(rows.map(r => [r.id, r.expected]));
  let correct = 0, routed = 0, routeHits = 0, actualLinks = 0, proposed = 0, linkHits = 0;
  const emergencies = [], missed = [], falseAlarms = [];
  for (const [i, p] of predictions.entries()) {
    const gold = expected.get(p.id);
    if (p.category === gold.category) correct++;
    if (p.department) {
      routed++;
      if (gold.department_ids.includes(p.department)) routeHits++;
    }
    if (gold.emergency_indicators.length) {
      emergencies.push(p.id);
      if (p.priority !== 'P1') missed.push(p.id);
    } else if (p.priority === 'P1') falseAlarms.push(p.id);
    if (gold.incident_id) actualLinks += rows.slice(0, i).filter(r => r.expected.incident_id === gold.incident_id).length;
    proposed += p.links.length;
    linkHits += p.links.filter(id => gold.incident_id && expected.get(id).incident_id === gold.incident_id).length;
  }
  const rate = (n, d) => d ? Number((n / d).toFixed(4)) : null;
  const ms = predictions.map(p => p.ms).sort((a, b) => a - b);
  const quantile = q => Number(ms[Math.ceil(q * ms.length) - 1].toFixed(2));
  console.log(JSON.stringify({
    engine: api ? 'configured extraction API and browser retrieval' : 'browser rules',
    cases: rows.length, classification_correct: correct, classification_accuracy: rate(correct, rows.length),
    route_candidates: routed, correct_candidates: routeHits, department_precision: rate(routeHits, routed),
    route_abstentions: rows.length - routed, route_coverage: rate(routed, rows.length),
    duplicate_pairs: actualLinks, proposed_pairs: proposed, correct_pairs: linkHits,
    incident_link_precision: rate(linkHits, proposed), incident_link_recall: rate(linkHits, actualLinks),
    emergency_cases: emergencies.length, emergency_false_negatives: missed, emergency_false_positives: falseAlarms,
    latency_ms_p50: quantile(.5), latency_ms_p95: quantile(.95), estimated_api_cost_usd_per_case: api ? null : 0,
  }, null, 2));
} finally { await vite.close(); }
