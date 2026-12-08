import { useEffect, useState } from 'react';
import { request } from '../lib/live';
import { departmentName } from '../lib/vera';
type Group = {
  area_kind: string;
  verified: number;
  breakdown: Record<string, number | null>;
  benchmark_hours: number | null;
  trend_pp: number | null;
  location_id: string;
  district: string | null;
  area: string;
  department: string;
  category: string;
  severity: string;
  complexity: string;
  volume: number;
  median_resolution_hours: number | null;
  sla_percent: number | null;
  sustained_repair_percent: number | null;
  satisfaction: number | null;
  reopened: number;
  repeat_incidents: number;
  backlog: number;
  timely_updates_percent: number | null;
  score: number | null;
  rank: number | null;
};
type Report = {
  weights: Record<string, number>;
  groups: Group[];
  areas: { id: string; name: string; kind: string }[];
};
export default function Performance() {
  const [version, bump] = useState(0);
  const [filters, setFilters] = useState({
      category: '',
      district: '',
      administration: '',
      area: '',
      month: '',
      quarter: '',
    }),
    [data, setData] = useState<Report | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    setError('');
    request<Report>('/performance?' + new URLSearchParams(filters), {})
      .then((d) => {
        if (active) setData(d);
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [filters, version]);
  function change(key: keyof typeof filters, value: string) {
    setFilters((v) => ({
      ...v,
      [key]: value,
      ...(key === 'month' ? { quarter: '' } : key === 'quarter' ? { month: '' } : {}),
    }));
  }
  const areas = data?.areas || [],
    year = new Date().getFullYear();
  const options = {
    category: ['water', 'power', 'road', 'streetlight', 'sanitation', 'municipal', 'school', 'anganwadi'].map(
      (v) => [v, v],
    ),
    district: areas.filter((v) => v.kind === 'district').map((v) => [v.id, v.name]),
    administration: areas
      .filter((v) =>
        ['block', 'development_block', 'municipal_corporation', 'municipality', 'subdistrict'].includes(
          v.kind,
        ),
      )
      .map((v) => [v.id, v.name]),
    area: areas.map((v) => [v.id, v.name + ' · ' + v.kind]),
    quarter: Array.from({ length: 20 }, (_, i) => {
      const v = year - Math.floor(i / 4) + '-Q' + (4 - (i % 4));
      return [v, v];
    }),
  };
  return (
    <section className="service-card space-y-3">
      <h2>Department Leaderboard</h2>
      <div className="form-grid">
        {(Object.keys(options) as (keyof typeof options)[]).map((k) => (
          <label key={k}>
            {
              {
                category: 'Issue category',
                district: 'District',
                administration: 'Block or municipality',
                area: 'Local administration',
                quarter: 'Quarter',
              }[k]
            }
            <select className="field" value={filters[k]} onChange={(e) => change(k, e.target.value)}>
              <option value="">All</option>
              {options[k].map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        ))}
        <label>
          Month
          <input
            type="month"
            className="field"
            value={filters.month}
            onChange={(e) => change('month', e.target.value)}
          />
        </label>
      </div>
      <p>
        Demonstration scorecard · Default period is the last 90 days. Comparisons group routine civic
        incidents by issue, severity and coordination complexity. Each area needs five incidents. Scores need
        five rated repairs and five assessable review deadlines.
      </p>
      <details>
        <summary>How the score is calculated</summary>
        <p>
          {Object.entries(data?.weights || {})
            .map(([k, v]) => v + '% ' + k)
            .join(' · ')}
          . Repair quality measures sustained, citizen-confirmed closures. Efficiency measures confirmed
          repairs completed within the cohort median turnaround (one-hour minimum). Reopening reduces the
          sustained repair rate. Comparisons require the same administration type, workload band, issue
          category, severity and coordination complexity.
        </p>
      </details>
      {error ? (
        <p role="alert">
          {error} <button onClick={() => bump((v) => v + 1)}>Retry</button>
        </p>
      ) : !data ? (
        <p>Loading results…</p>
      ) : data.groups.length ? (
        data.groups.map((g) => (
          <article
            className="v-inset"
            key={[g.location_id, g.department, g.category, g.severity, g.complexity].join('/')}
          >
            <h3>
              {g.district} · {g.area} · {departmentName(g.department)}
            </h3>
            {g.rank === 1 && <strong>Leading comparable unit</strong>}
            <p>
              {g.area_kind.replaceAll('_', ' ')} · {g.verified} verified repairs
            </p>
            <p>
              {g.volume} incidents · {g.severity} · {g.complexity} · Rank {g.rank ?? 'unavailable'} · Score{' '}
              {g.score ?? 'insufficient sample'}
            </p>
            <p>
              Median resolution · {g.median_resolution_hours ?? '—'} h · SLA met · {g.sla_percent ?? '—'}% ·
              Sustained repairs · {g.sustained_repair_percent ?? '—'}% · Satisfaction ·{' '}
              {g.satisfaction ?? '—'}/5
            </p>
            <p>
              {g.reopened} reopened · {g.repeat_incidents} repeat repair cycles · {g.backlog} open · Timely
              updates · {g.timely_updates_percent ?? '—'}%
            </p>
            <details>
              <summary>Performance breakdown and trend</summary>
              {Object.entries(g.breakdown).map(([k, v]) => (
                <p key={k}>
                  {k} · {v ?? 'Insufficient sample'} / 100
                </p>
              ))}
              <p>
                Turnaround benchmark · {g.benchmark_hours ?? '—'} h. Change in verified closure rate between
                the two halves of this intake period ·{' '}
                {g.trend_pp === null ? 'Insufficient sample' : g.trend_pp + ' percentage points'}.
              </p>
            </details>
          </article>
        ))
      ) : (
        <p>No area meets the publication threshold for this selection.</p>
      )}
    </section>
  );
}
