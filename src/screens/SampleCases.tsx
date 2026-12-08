import { useEffect, useState } from 'react';
import { languages, loadCatalog, type Catalog } from '../lib/datasets';

const words = (value: string) => value.replaceAll('_', ' ');

export default function SampleCases() {
  const [catalog, setCatalog] = useState<Catalog>();
  const [error, setError] = useState(false);
  const [attempt, retry] = useState(0);
  const [query, setQuery] = useState('');
  const [language, setLanguage] = useState('');
  const [selected, setSelected] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    loadCatalog(controller.signal).then(data => {
      if (!controller.signal.aborted) setCatalog(data);
    }).catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [attempt]);

  const rows = catalog?.reports.filter(row =>
    (!language || row.language === language) &&
    [row.id, row.text, row.expected.category, row.expected.incident_id, row.expected.disposition,
      ...row.expected.emergency_indicators, ...row.scenario_events.map(e => e.type)]
      .some(value => value && words(value).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())));
  const row = rows?.find(r => r.id === selected) ?? rows?.[0];
  const gold = row?.expected;
  const place = catalog?.lgd.entities.find(p => p.id === row?.location_id);
  const desks = catalog?.directory.departments.filter(d => gold?.department_ids.includes(d.id));
  const members = catalog?.reports.filter(r => gold?.incident_id && r.expected.incident_id === gold.incident_id) ?? [];
  function showIncident(id: string) {
    setLanguage(''); setQuery(id); setSelected('');
  }

  return <div className="mx-auto max-w-[1100px] px-4 sm:px-6 py-8">
    <h1 className="font-display text-[28px] font-semibold">Sample cases</h1>
    {error ? <p role="alert">The sample catalog could not be loaded. <button className="underline" onClick={() => { setError(false); retry(n => n + 1); }}>Retry</button></p>
      : !catalog ? <p role="status">Loading sample cases…</p>
      : <>
        <p className="mt-1 text-muted">{catalog.reports.length} synthetic reports with expected routing and simulated case histories.</p>
        <div className="grid sm:grid-cols-[12rem_1fr] gap-4 my-5">
          <div><label htmlFor="sample-language">Language</label><select id="sample-language" className="field mt-1" value={language} onChange={e => setLanguage(e.target.value)}>
            <option value="">All languages</option>{Object.entries(languages).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
          </select></div>
          <label>Search samples<input type="search" className="field mt-1" value={query} onChange={e => setQuery(e.target.value)}
            placeholder="Case ID, incident, issue or event" /></label>
        </div>
        {row && gold ? <section className="panel p-5 space-y-4">
          <div><label htmlFor="sample-report">Report ({rows!.length} matching)</label><select id="sample-report" className="field mt-1" value={row.id} onChange={e => setSelected(e.target.value)}>
            {rows!.map(r => <option key={r.id} value={r.id}>{r.id} · {languages[r.language]} · {r.text.slice(0, 65)}</option>)}
          </select></div>
          <blockquote className="border-l-2 border-indigo pl-4 text-lg" lang={row.language === 'hinglish' ? 'hi-Latn' : row.language}>{row.text}</blockquote>
          <dl className="grid sm:grid-cols-2 gap-4 text-sm">
            <div><dt className="text-muted">Reported area</dt><dd>{place ? <>{place.name} · {words(place.kind)} · LGD {place.lgd_code}</> : 'Location missing'}</dd></div>
            <div><dt className="text-muted">Expected classification</dt><dd>{gold.category} · {gold.urgency} · {words(gold.disposition)}</dd></div>
            {gold.emergency_indicators.length > 0 && <div><dt className="text-muted">Emergency indicators</dt><dd>{gold.emergency_indicators.map(words).join(', ')}</dd></div>}
            <div><dt className="text-muted">Demo routing</dt><dd>{desks?.length ? desks.map(d => <div key={d.id}>{d.name} ({d.id})
              <div>Demonstration SLA · {d.demo_first_review_hours} hours to first review</div>
              <div>Escalation · {d.escalation_authority}</div></div>) : 'Abstain pending review'}</dd></div>
            {gold.clarification && <div><dt className="text-muted">Clarification</dt><dd>{gold.clarification}</dd></div>}
            {gold.incident_id && <div><dt className="text-muted">Expected incident</dt><dd><button className="underline" onClick={() => showIncident(gold.incident_id!)}>{gold.incident_id} · {members.length} {members.length === 1 ? 'report' : 'reports'}</button></dd></div>}
            {gold.distinct_from.length > 0 && <div><dt className="text-muted">Keep separate from</dt><dd>{gold.distinct_from.map(id => <button key={id} className="underline" onClick={() => showIncident(id)}>{id}</button>)}</dd></div>}
          </dl>
          {row.scenario_events.length > 0 && <div>
            <h2 className="font-semibold">Simulated case history</h2>
            <ol className="list-decimal pl-6 text-sm space-y-2 mt-2">{row.scenario_events.map((e, i) =>
              <li key={i}><strong>{words(e.type)}</strong> · {e.actor}
                <div className="text-muted">{Object.entries(e).filter(([key]) => key !== 'type' && key !== 'actor')
                  .map(([key, value]) => `${words(key)} · ${words(String(value))}`).join(' / ')}</div></li>)}</ol>
          </div>}
          <p className="text-xs text-muted">Demo desks and review times are assumed. Administrative names and codes come from the Ministry of Panchayati Raj snapshot of {catalog.lgd.retrieved_on}. <a className="underline" href={catalog.lgd.directory_url}>Local Government Directory</a></p>
        </section> : <p role="status">No samples match these filters.</p>}
      </>}
  </div>;
}
