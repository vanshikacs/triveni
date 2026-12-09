import { workspaceSession } from '../lib/workspace';
﻿import { lazy, Suspense, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  Building2,
  FileBarChart2,
  House,
  MapPin,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Video,
  Zap,
} from 'lucide-react';
import { useInterface } from '../lib/interface';
import { request } from '../lib/live';
import { errorText } from '../lib/workflow';
import {
  band,
  category,
  compare,
  demoFacts,
  demoRows,
  isSection,
  readChanges,
  sections,
  titleCase,
  type Facts,
  type Incident,
  type Section,
} from '../lib/vera';
import { Analytics, Overview, Panel, type LinkTo } from './VeraPanels';
import { Authorities, Register } from './VeraRegister';
import { MapView, Orchestrator, Room, Rooms, Timeline, Updates } from './VeraIncident';
import './vera.css';
const MapCanvas = lazy(() => import('./VeraMap')),
  Geography = lazy(() => import('./Geography')),
  Drishti = lazy(() => import('./Drishti'));
const icons = [House, AlertTriangle, Zap, Radio, MapPin, Video, Building2, FileBarChart2, BarChart3];
const titles: Record<Section, [string, string]> = {
  overview: [
    'Department overview',
    'Active incidents, response readiness, triage and department assignments.',
  ],
  priority: [
    'Assigned Incidents',
    'Filter incident reports, review evidence and coordinate the next action.',
  ],
  orchestrator: [
    'Response Orchestrator',
    'Multi-agency coordination, response planning, location and voice triage.',
  ],
  updates: ['Live Communications', 'Two-way situation reports, verified updates and case evidence.'],
  map: ['Tactical Response Map', 'Incident geography, reported positions and verified resource overlays.'],
  rooms: [
    'Emergency Video Coordination Mesh',
    'Private incident rooms for authorized participants and field responders.',
  ],
  authorities: [
    'Authority Dispatch Routing Matrix',
    'Department responsibility, jurisdiction and demonstration first-review targets.',
  ],
  reports: [
    'Incident Audit & Compliance Reports',
    'Filter and export the incident register for this workspace.',
  ],
  analytics: [
    'Aggregated Civic Intelligence & Analytics',
    'Incident inflow, risk distribution and review performance.',
  ],
};
export default function VeraWorkspace({
  view,
  chosen,
  demo,
}: {
  view: string;
  chosen?: string;
  demo: boolean;
}) {
  const section: Section = isSection(view) ? view : 'overview';
  const { staff } = useInterface();
  const token = demo ? undefined : staff?.token;
  const link: LinkTo = (s, id) => '#' + (demo ? 'exercise/' : '') + (!demo && (s==='updates'||s==='rooms')?'messages':s) + (id ? '/' + encodeURIComponent(id) : '') + (!demo && s==='rooms' && id ? '/room' : '');
  const [changes, setChanges] = useState(readChanges),
    [data, setData] = useState<Incident[] | null>(null),
    [detail, setDetail] = useState<Facts | null>(null),
    [revision, bump] = useState(0),
    [error, setError] = useState(''),
    [detailError, setDetailError] = useState(''),
    [, setSync] = useState(0),
    [loading, setLoading] = useState(false);
  const [region, setRegion] = useState('All'),
    [risk, setRisk] = useState('All'),
    [district,setDistrict]=useState('All'),
    [query, setQuery] = useState('');
  const [overviewCase, selectOverviewCase] = useState<string | null>(null);
  useEffect(() => {
    setRegion('All');
    setRisk('All');
    setDistrict('All');
    setQuery('');
  }, [section, demo]);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    if (demo) {
      setSync(Date.now() / 1000);
      setLoading(false);
      return;
    }
    if (!token) return;
    const load = async () => {
      try {
        const v = await request<{ incidents: Incident[]; as_of: number }>('/officer/command-center', {
          Authorization: 'Bearer ' + token,
        });
        if (active) {
          setData(v.incidents);
          setSync(v.as_of);
          setError('');
        }
      } catch (e) {
        if (active) {
          setError(errorText(e));
          setData(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') void load();
    }, 20000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [demo, token, revision]);
  const rows = demo ? demoRows(changes) : data || [];
  const visible = rows.filter(
    (r) =>
      (section !== 'map' ||
        ((chosen===r.incident_id||r.cases.includes(chosen||'')||!['verified','rejected'].includes(r.status)) && (district==='All'||district===r.district) && [r.area,r.address,r.district,r.incident_id,category(r),r.summary].join(' ').toLowerCase().includes(query.trim().toLowerCase()) && (region === 'All' || category(r) === region) && (risk === 'All' || band(r) === risk))) &&
      (section !== 'updates' ||
        [r.incident_id, r.summary, category(r)].join(' ').toLowerCase().includes(query.trim().toLowerCase())),
  );
  const focused = section === 'overview' && !demo ? overviewCase || chosen : chosen;
  const matched = visible.find((item) => item.incident_id === focused || item.cases.includes(focused || ''));
  const selected =
    matched ||
    (!focused ? [...visible].sort(compare)[0] : undefined);
  const r =
      selected && focused && selected.cases.includes(focused)
        ? { ...selected, cases: [focused, ...selected.cases.filter((id) => id !== focused)] }
        : selected,
    cid = r?.cases[0];
  const needsDetail =
    (['orchestrator', 'updates', 'map', 'overview'].includes(section) || (section === 'rooms' && !!chosen));
  useEffect(() => {
    let active = true;
    setDetail(null);
    setDetailError('');
    if (demo || !token || !cid || !needsDetail) return;
    const load = async () => {
      try {
        const v = await request<Facts>('/officer/command-center/' + cid, {
          Authorization: 'Bearer ' + token,
        });
        if (active) {
          setDetail(v);
          setDetailError('');
        }
      } catch (e) {
        if (active) {
          setDetail(null);
          setDetailError(errorText(e));
        }
      }
    };
    void load();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') void load();
    }, 20000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [cid, needsDetail, token, demo, revision]);
  const facts = demo && r ? demoFacts(r, changes) : detail?.case.id === cid ? detail : null;
  const h = titles[section],
    Icon = icons[sections.findIndex(([v]) => v === section)];
  async function refresh() {
    bump((n) => n + 1);
  }
  function record(kind: string, note: string) {
    if (!demo || !r) return;
    const all = readChanges();
    all[r.incident_id] = [
      ...(all[r.incident_id] || []),
      { at: Date.now() / 1000, actor: 'exercise coordinator', kind, note },
    ];
    workspaceSession.setItem('triveni-vera-exercise', JSON.stringify(all));
    setChanges(all);
  }
  const props =
    r && facts
      ? { r, rows: visible, facts, token, link, refresh, record, changes: changes[r.incident_id] || [] }
      : null;
  const syncButton = (
    <button className="v-sync" aria-label="Refresh incidents" onClick={refresh} disabled={loading}>
      <RefreshCw size={15} /> {section === 'overview' ? 'Sync grid' : ''}
    </button>
  );
  const choose = (
    <select
      aria-label="Select incident"
      value={section === 'rooms' && !chosen ? '' : r?.incident_id || ''}
      onChange={(e) => (location.hash = link(section, e.target.value))}
    >
      {section === 'rooms' && <option value="">Select a room</option>}
      {visible.map((item) => (
        <option value={item.incident_id} key={item.incident_id}>
          {titleCase(category(item))} · {item.incident_id}
        </option>
      ))}
    </select>
  );
  const ready = demo || data !== null;
  const overviewMap = section === 'overview' && token ? (
    <Suspense fallback={<p role="status">Loading incident map…</p>}>
      <Geography token={token} initial={chosen} embedded onCaseChange={selectOverviewCase} refreshVersion={revision} />
    </Suspense>
  ) : null;
  return (
    <section className="vera operations-content"><div className="v-main">
        {demo&&<nav className="context-tabs" aria-label="Fictional exercise">{sections.map(([key,label])=><a href={link(key)} key={key} aria-current={key===section?'page':undefined}>{key==='overview'?'Exercise overview':label}</a>)}</nav>}
        <div className={'v-banner ' + (section === 'overview' ? 'overview' : '')}>
          <div className="v-banner-title">
            {section === 'overview' ? (
              <i className="v-beacon" />
            ) : (
              <span className="v-title-icon">
                <Icon size={21} />
              </span>
            )}
            <h1>{h[0]}</h1>
            <span className="v-tag">
              {demo
                ? 'Fictional exercise'
                : section === 'priority'
                  ? rows.length + ' incidents'
                  : 'Staff workspace'}
            </span>
            <p>{h[1]}</p>
          </div>
          <div className="v-banner-actions">
            {section === 'overview' && (
              <a className="v-btn rose" href="#report">
                <Plus size={15} />
                Report issue
              </a>
            )}
            {section === 'priority' && ready && (
              <>
                <span className="v-count">
                  Critical<b>{rows.filter((r) => r.priority === 'P1').length}</b>
                </span>
                <span className="v-count">
                  Active total<b>{rows.filter((r) => r.status !== 'verified').length}</b>
                </span>
              </>
            )}
            {['orchestrator', 'rooms'].includes(section) && rows.length > 0 && choose}
            {syncButton}
          </div>
        </div>
        {error && (
          <p className="v-panel" role="alert">
            {error} <button onClick={refresh}>Retry</button>
          </p>
        )}
        {!ready && !error && <p role="status">Loading authorized incidents…</p>}
        {!ready && error && overviewMap}
        {ready && (
          <>
            {section === 'overview' ? (
              <>
                <Overview rows={rows} link={link} mapCaseId={overviewCase || undefined}>
                  {overviewMap}
                </Overview>
                {demo && r && (
                  <div className="v-columns">
                    <Panel title="Tactical response map" icon={MapPin}>
                      <Suspense>
                        <MapCanvas
                          rows={rows.filter(item=>!['verified','rejected'].includes(item.status))}
                          selected={r.incident_id}
                          onPick={(id) => (location.hash = link('map', id))}
                          token={token}
                        />
                      </Suspense>
                    </Panel>
                    {facts && <Timeline facts={facts} />}
                  </div>
                )}
                {!demo && facts && <Timeline facts={facts} showCaseLink />}
              </>
            ) : section === 'priority' || section === 'reports' ? (
              <Register key={section} rows={rows} link={link} report={section === 'reports'} token={token} />
            ) : section === 'authorities' ? (
              <Authorities rows={rows} />
            ) : section === 'analytics' ? (
              <Analytics
                rows={rows}
                more={
                  token ? (
                    <Suspense>
                      <Drishti token={token} />
                    </Suspense>
                  ) : undefined
                }
              />
            ) : (
              <>
                {section === 'updates' && (
                  <>
                    <label className="v-search">
                      <Search size={16} />
                      <input
                        placeholder="Search active incident…"
                        aria-label="Search active incident"
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                    </label>
                    <div className="v-incident-tabs">
                      {visible.map((item) => (
                        <a
                          key={item.incident_id}
                          aria-current={item.incident_id === r?.incident_id ? 'page' : undefined}
                          href={link(section, item.incident_id)}
                        >
                          <Radio size={16} />
                          <div>
                            <strong>{titleCase(category(item))}</strong>
                            <code>
                              {item.incident_id} · {band(item)}
                            </code>
                          </div>
                        </a>
                      ))}
                    </div>
                  </>
                )}
                {section === 'map' && (
                  <div className="v-tools">
                    {choose}
                    <select
                      aria-label="Map category"
                      value={region}
                      onChange={(e) => setRegion(e.target.value)}
                    >
                      {['All', ...new Set(rows.map(category))].map((v) => (
                        <option key={v} value={v}>
                          {v === 'All' ? 'All categories' : titleCase(v)}
                        </option>
                      ))}
                    </select>
                    <input aria-label="Search map incidents" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search incidents or area"/><select aria-label="Map district" value={district} onChange={e=>setDistrict(e.target.value)}><option value="All">All districts</option>{[...new Set(rows.map(r=>r.district).filter(Boolean))].map(d=><option key={d} value={d!}>{d}</option>)}</select>
                    <select aria-label="Map severity" value={risk} onChange={(e) => setRisk(e.target.value)}>
                      {['All', 'Critical', 'High', 'Medium', 'Low', 'Awaiting review'].map((v) => (
                        <option value={v} key={v}>
                          {v === 'All' ? 'All risk levels' : v}
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={() => {
                        setRegion('All');
                        setRisk('All');setDistrict('All');setQuery('');
                      }}
                    >
                      Reset
                    </button>
                  </div>
                )}
                {section === 'rooms' && !chosen ? (
                  <Rooms rows={rows} link={link} />
                ) : !r ? (
                  <p className="v-panel">
                    {chosen
                      ? 'Selected incident unavailable in this workspace.'
                      : 'No incidents in this selection.'}
                  </p>
                ) : props ? (
                  section === 'orchestrator' ? (
                    <Orchestrator
                      key={r.incident_id + (location.hash.endsWith('/brief') ? '/brief' : '')}
                      {...props}
                    />
                  ) : section === 'updates' ? (
                    <Updates key={r.incident_id} {...props} />
                  ) : section === 'map' ? (
                    <MapView {...props} />
                  ) : (
                    <>
                      <a href={link('rooms')}>← All video rooms</a>
                      <Room key={r.incident_id} {...props} />
                    </>
                  )
                ) : (
                  !detailError && <p role="status">Loading incident record…</p>
                )}
              </>
            )}
          </>
        )}
        {detailError && (
          <p role="alert">
            {detailError} <button onClick={refresh}>Retry record</button>
          </p>
        )}
      </div></section>
  );
}
