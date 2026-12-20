import { MapPin } from 'lucide-react';
import { useInterface } from '../lib/interface';
import { useEffect, useState } from 'react';
import { request } from '../lib/live';
import { departmentName } from '../lib/vera';
type Group = {
  workload_band: string;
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
const humanCategory=(s:string)=>({water:'Water',power:'Electricity',road:'Roads',sanitation:'Sanitation'}[s]||s);
export default function Performance() {
  const { staff } = useInterface();
  const [version, bump] = useState(0),
    [category, categoryTo] = useState(''),
    [district, districtTo] = useState(''),
    [period, periodTo] = useState('90'),
    [area, areaTo] = useState('');
  const [data, save] = useState<Report | null>(null),
    [error, fail] = useState(''),
    [loading, busy] = useState(true);
  useRecordRefresh(bump);
  useEffect(() => {
    let valid = true;
    busy(true);
    fail('');
    const today = new Date(),
      month = today.toISOString().slice(0, 7);
    const quarter = today.getUTCFullYear() + '-Q' + (Math.floor(today.getUTCMonth() / 3) + 1);
    const params = new URLSearchParams({
      category,
      district,
      area,
      month: period === 'month' ? month : '',
      quarter: period === 'quarter' ? quarter : '',
    });
    request<Report>('/performance?' + params, {})
      .then((result) => {
        if (valid) save(result);
      })
      .catch(() => {
        if (valid) fail('Scorecards could not be loaded.');
      })
      .finally(() => {
        if (valid) busy(false);
      });
    return () => {
      valid = false;
    };
  }, [version, category, district, area, period]);
  const groups = data?.groups || [],
    areas = data?.areas || [];
  const sets = new Map<string, Group[]>();
  for (const g of groups) {
    if (!category && g.rank !== 1) continue;
    const key = [
      ...(!category ? [humanCategory(g.category)+' champions'] : []),
      g.district || 'District unverified',
      g.area_kind.replaceAll('_', ' '),
      g.severity,
      g.workload_band,
      g.complexity,
    ].join(' · ');
    sets.set(key, [...(sets.get(key) || []), g]);
  }
  return (
    <section className="honour-card performance-card">
      <h1>Department Performance Leaderboard</h1>
      <p>Compare service performance within the same category.</p>
      <h2>Department category</h2>
      <div aria-label="Department category" className="category-rail">
        {Object.entries({
          '': 'All',
          water: 'Water',
          power: 'Electricity',
          road: 'Roads',
          sanitation: 'Sanitation',
          streetlight: 'Streetlights',
          education: 'Schools',
          anganwadi: 'Anganwadi',
          municipal: 'Municipal',
        }).map(([key, label]) => (
          <button key={key} aria-pressed={key === category} onClick={() => categoryTo(key)}>
            {label}
          </button>
        ))}
      </div>
      <div className="ranking-filters">
        <label>
          <MapPin size={16} />
          <select
            aria-label="District"
            value={district}
            onChange={(e) => {
              districtTo(e.target.value);
              areaTo('');
            }}
          >
            <option value="">All districts</option>
            {areas
              .filter((a) => a.kind === 'district')
              .map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} district
                </option>
              ))}
          </select>
        </label>
        <label>
          <select aria-label="Reporting period" value={period} onChange={(e) => periodTo(e.target.value)}>
            <option value="90">Last 90 days</option>
            <option value="month">Current month</option>
            <option value="quarter">Current quarter</option>
          </select>
        </label>
      </div>
      {error ? (
        <p role="alert">
          {error} <button onClick={() => bump((i) => i + 1)}>Retry</button>
        </p>
      ) : loading ? (
        <p role="status">Loading verified outcomes…</p>
      ) : sets.size ? (
        [...sets].map(([key, rows]) => (
          <section key={key} className="rank-cohort">
            <h3>{key}</h3>
            {rows.map((g) => (
              <details
                className={'rank-unit ' + (g.rank === 1 ? 'rank-first' : '')}
                key={g.location_id + g.department}
              >
                <summary>
                  <span className="rank-position">{g.rank ? '#' + g.rank : '—'}</span>
                  <span className="rank-body">
                    <strong>{g.area}</strong><small>{g.volume} assessed incidents</small>
                    <progress max={100} value={g.score ?? 0} aria-label={g.area + ' performance'} />
                  </span>
                  <b>{g.score == null ? 'Awaiting evidence' : g.score + '/100'}</b>
                </summary>
                <div className="unit-outcome">
                  <p>
                    {departmentName(g.department)} · {g.verified} verified repairs / {g.volume} incidents ·{' '}
                    {g.reopened} reopened.
                  </p>
                  {!g.rank && <p>A rank needs another eligible comparable unit.</p>}
                  <p>
                    Median resolution {g.median_resolution_hours ?? '—'} h · SLA met {g.sla_percent ?? '—'}% ·
                    Feedback {g.satisfaction ?? '—'}/5.
                  </p>
                  <p>
                    {Object.entries(g.breakdown)
                      .map(([k, v]) => k + ' ' + (v ?? '—'))
                      .join(' · ')}
                  </p>
                  {staff && (
                    <p>
                      Backlog {g.backlog} · Timely updates {g.timely_updates_percent ?? '—'}% · Closure-rate
                      trend {g.trend_pp ?? 'Insufficient evidence'}.
                    </p>
                  )}
                </div>
              </details>
            ))}
          </section>
        ))
      ) : (
        <p>No area meets the publication threshold for this selection.</p>
      )}
      <details>
        <summary>Filters</summary>
        <label>
          Service area{' '}
          <select value={area} onChange={(e) => areaTo(e.target.value)}>
            <option value="">All comparable areas</option>
            {areas.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} · {a.kind}
              </option>
            ))}
          </select>
        </label>
      </details>
      <details>
        <summary>How performance is measured</summary>
        <p>
          Demonstration scoring uses verified outcomes, first-review deadlines, peer turnaround, feedback and
          reopening. A score needs five verified repairs, five ratings and five assessable deadlines. Units
          share a district, issue category, severity, area type, complexity and workload band.
        </p>
        <p>
          {Object.entries(data?.weights || {})
            .map(([k, v]) => v + '% ' + k)
            .join(' · ')}
        </p>
      </details>
    </section>
  );
}
import {useRecordRefresh} from '../lib/live';
