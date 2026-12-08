import { useState } from 'react';
import { ArrowDownUp, Building2, Clock3, Download, Filter, MapPin, Search, ShieldCheck } from 'lucide-react';
import directory from '../../data/department_directory.json';
import { api, request } from '../lib/live';
import { saveFile, useTask } from '../lib/workflow';
import { band, category, compare, departmentName, exportCsv, titleCase, type Incident } from '../lib/vera';
import { Card, Risk, type LinkTo } from './VeraPanels';

function Choices({
  label,
  value,
  values,
  onChange,
}: {
  label: string;
  value: string;
  values: string[];
  onChange: (v: string) => void;
}) {
  return (
    <div className="v-choices">
      <small>{label}</small>
      {['All', ...values].map((v) => (
        <button key={v} aria-pressed={v === value} onClick={() => onChange(v)}>
          {titleCase(v)}
        </button>
      ))}
    </div>
  );
}
function Table({ rows, link }: { rows: Incident[]; link: LinkTo }) {
  return (
    <div className="v-table-scroll">
      <table>
        <thead>
          <tr>
            {[
              'Report date',
              'Incident ID',
              'Category',
              'Risk',
              'Status',
              'Location',
              'Assigned department',
            ].map((s) => (
              <th key={s}>{s}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.incident_id}>
              <td>
                {new Date(r.received * 1000).toLocaleString('en-IN', {
                  dateStyle: 'short',
                  timeStyle: 'short',
                })}
              </td>
              <td>
                <a href={link('orchestrator', r.incident_id)}>{r.incident_id}</a>
              </td>
              <td>{titleCase(category(r))}</td>
              <td>
                <Risk r={r} />
              </td>
              <td>{titleCase(r.status)}</td>
              <td>{r.address || 'Unverified'}</td>
              <td>{departmentName(r.department)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Register({
  rows,
  link,
  report,
  token,
}: {
  rows: Incident[];
  link: LinkTo;
  report: boolean;
  token?: string;
}) {
  const [query, q] = useState(''),
    [risk, setRisk] = useState('All'),
    [cat, setCat] = useState('All'),
    [status, setStatus] = useState('All'),
    [table, setTable] = useState(report),
    [sort, setSort] = useState('priority'),
    [start, setStart] = useState(''),
    [end, setEnd] = useState('');
  const task = useTask();
  const [summaryDesk,chooseDesk]=useState(''),[summaryDays,chooseDays]=useState('30');
  const availableDesks=[...new Set(rows.map(r=>r.department).filter((d):d is string=>!!d))].sort();
  const effectiveDesk=summaryDesk||availableDesks[0]||'';
  async function downloadSummary(){
    const params=new URLSearchParams({department:effectiveDesk,days:summaryDays});
    const response=await fetch(api+'/officer/cases/department-summary?'+params,{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    if(!response.ok||!response.headers.get('Content-Type')?.includes('application/pdf'))throw Error('The department summary could not be downloaded.');
    const url=URL.createObjectURL(await response.blob());
    const a=document.createElement('a');a.href=url;a.download=effectiveDesk+'-'+summaryDays+'days.pdf';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }
  const cats = [...new Set(rows.map(category))].sort(),
    states = [...new Set(rows.map((r) => r.status))].sort();
  const filtered = rows
    .filter((r) => {
      const d = new Date(r.received * 1000).toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
      return (
        (risk === 'All' || risk === band(r)) &&
        (cat === 'All' || cat === category(r)) &&
        (status === 'All' || status === r.status) &&
        (!start || d >= start) &&
        (!end || d <= end) &&
        [r.incident_id, ...r.cases, r.summary, r.address, r.district, category(r), r.department]
          .join(' ')
          .toLowerCase()
          .includes(query.trim().toLowerCase())
      );
    })
    .sort(
      sort === 'newest'
        ? (a, b) => b.received - a.received
        : sort === 'oldest'
          ? (a, b) => a.received - b.received
          : compare,
    );
  async function download(format: 'csv' | 'json' = 'csv') {
    if (token) {
      const records = await request<Record<string, unknown>[]>(
        '/officer/export',
        { Authorization: 'Bearer ' + token },
        { kind: 'incidents', ids: filtered.map((r) => r.incident_id) },
      );
      if (format === 'json') saveFile('triveni-scoped-incidents.json', records);
      else exportCsv(records);
    } else
      exportCsv(
        filtered.map((r) => ({
          incident_id: r.incident_id,
          category: category(r),
          priority: band(r),
          status: r.status,
          location: r.address,
          department: departmentName(r.department),
          reported_at: new Date(r.received * 1000).toISOString(),
          source: 'fictional exercise',
        })),
      );
  }
  const dropdown = (label: string, values: string[], current: string, set: (s: string) => void) => (
    <select aria-label={label} value={current} onChange={(e) => set(e.target.value)}>
      <option value="All">All {label}</option>
      {values.map((v) => (
        <option key={v} value={v}>
          {titleCase(v)}
        </option>
      ))}
    </select>
  );
  return (
    <>
      {report&&token&&availableDesks.length>0&&<section className="v-panel v-tools" aria-label="Department performance summary">
        <strong>Department performance summary</strong>
        <select aria-label="Summary department" value={effectiveDesk} onChange={e=>chooseDesk(e.target.value)}>{availableDesks.map(d=><option key={d} value={d}>{departmentName(d)}</option>)}</select>
        <select aria-label="Summary period" value={summaryDays} onChange={e=>chooseDays(e.target.value)}>{['7','30','90','365'].map(days=><option key={days} value={days}>Last {days} days</option>)}</select>
        <button disabled={task.busy} onClick={()=>void task.run(downloadSummary)}><Download size={15}/>Download summary PDF</button>
      </section>}
      <section className="v-panel v-filters">
        <div className="v-tools">
          <label className="v-search">
            <Search size={16} />
            <input
              aria-label="Search incidents"
              placeholder={
                report ? 'Search report records…' : 'Search by category, description, address or ID…'
              }
              value={query}
              onChange={(e) => q(e.target.value)}
            />
          </label>
          {report ? (
            <>
              <button
                className="primary"
                disabled={!filtered.length || task.busy}
                onClick={() => void task.run(download)}
              >
                <Download size={15} />
                Export CSV ({filtered.length})
              </button>
              {token && <button disabled={!filtered.length || task.busy} onClick={() => void task.run(() => download('json'))}>Export JSON</button>}
            </>
          ) : (
            <>
              <div className="v-segmented">
                <button aria-pressed={table} onClick={() => setTable(true)}>
                  Table View
                </button>
                <button aria-pressed={!table} onClick={() => setTable(false)}>
                  Cards View
                </button>
              </div>
              <label className="v-sort">
                <ArrowDownUp size={15} />
                Sort{' '}
                <select value={sort} onChange={(e) => setSort(e.target.value)}>
                  <option value="priority">Priority (High → Low)</option>
                  <option value="newest">Newest first</option>
                  <option value="oldest">Oldest first</option>
                </select>
              </label>
            </>
          )}
        </div>
        {report ? (
          <div className="v-tools">
            {dropdown('categories', cats, cat, setCat)}
            {dropdown('statuses', states, status, setStatus)}
            {dropdown('risk levels', ['Critical', 'High', 'Medium', 'Low', 'Awaiting review'], risk, setRisk)}
            <input
              aria-label="Start date"
              type="date"
              value={start}
              max={end}
              onChange={(e) => setStart(e.target.value)}
            />
            <input
              aria-label="End date"
              type="date"
              min={start}
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </div>
        ) : (
          <div className="v-filter-line">
            <Filter size={13} />
            <Choices
              label="Risk"
              values={['Critical', 'High', 'Medium', 'Low']}
              value={risk}
              onChange={setRisk}
            />
            <Choices label="Category" values={cats} value={cat} onChange={setCat} />
            <Choices label="Status" values={states} value={status} onChange={setStatus} />
          </div>
        )}
        {task.error && <p role="alert">{task.error}</p>}
      </section>
      {!filtered.length ? (
        <p className="v-empty v-panel">No matching incidents.</p>
      ) : table ? (
        <Table rows={filtered} link={link} />
      ) : (
        <div className="v-cards">
          {filtered.map((r) => (
            <Card key={r.incident_id} r={r} link={link} />
          ))}
        </div>
      )}
    </>
  );
}
export function Authorities({ rows }: { rows: Incident[] }) {
  const [query, set] = useState('');
  const desks = directory.departments.filter((d) =>
    [d.name, d.id, ...d.issue_categories, ...d.jurisdictions]
      .join(' ')
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <>
      <label className="v-search">
        <Search size={16} />
        <input
          placeholder="Find a desk, category or jurisdiction…"
          aria-label="Find an authority"
          value={query}
          onChange={(e) => set(e.target.value)}
        />
      </label>
      <div className="v-cards authority-grid">
        {desks.map((d) => (
          <article key={d.id} className="v-authority">
            <header>
              <code>{d.issue_categories.join(' · ')}</code>
              <span className="v-tag">{d.jurisdictions.join(' / ')}</span>
            </header>
            <h3>
              <Building2 size={16} />
              {d.name}
            </h3>
            <p>
              <Clock3 size={14} />
              Demo first-review SLA <b>{d.demo_first_review_hours} hours</b>
            </p>
            <div className="v-dir-id">
              <ShieldCheck size={14} />
              {d.id}
              <br />
              {d.escalation_authority}
            </div>
            <footer>
              <span>
                <MapPin size={13} />
                Directory mapping
              </span>
              <code>{rows.filter((r) => r.department === d.id).length} incidents</code>
            </footer>
          </article>
        ))}
      </div>
      {!desks.length && <p className="v-empty">No matching desks.</p>}
    </>
  );
}
