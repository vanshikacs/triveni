import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Bell,
  Building2,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  FileBarChart2,
  House,
  MapPin,
  Menu,
  Moon,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Shield,
  ShieldCheck,
  Sun,
  Video,
  WifiOff,
  X,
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
  Drishti = lazy(() => import('./Drishti'));
const icons = [House, AlertTriangle, Zap, Radio, MapPin, Video, Building2, FileBarChart2, BarChart3];
const titles: Record<Section, [string, string]> = {
  overview: [
    'VERA Command Center',
    'Active incidents, response readiness, triage and department assignments.',
  ],
  priority: [
    '01 · Priority Incident Queue',
    'Filter incident reports, review evidence and coordinate the next action.',
  ],
  orchestrator: [
    '02 · VERA Response Orchestrator',
    'Multi-agency coordination, response planning, location and voice triage.',
  ],
  updates: ['03 · Live Incident Updates', 'Two-way situation reports, verified updates and case evidence.'],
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
  onLogout,
}: {
  view: string;
  chosen?: string;
  demo: boolean;
  onLogout: () => void;
}) {
  const section: Section = isSection(view) ? view : 'overview';
  const { staff } = useInterface();
  const token = demo ? undefined : staff?.token;
  const link: LinkTo = (s, id) => '#' + (demo ? 'vera/' : '') + s + (id ? '/' + encodeURIComponent(id) : '');
  const [changes, setChanges] = useState(readChanges),
    [data, setData] = useState<Incident[] | null>(null),
    [detail, setDetail] = useState<Facts | null>(null),
    [revision, bump] = useState(0),
    [error, setError] = useState(''),
    [detailError, setDetailError] = useState(''),
    [sync, setSync] = useState(0),
    [loading, setLoading] = useState(false);
  const [night, setNight] = useState(() => localStorage.getItem('triveni-vera-mode') === 'dark'),
    [drawer, setDrawer] = useState(false),
    [menu, setMenu] = useState(''),
    [online, setOnline] = useState(navigator.onLine);
  const [region, setRegion] = useState('All'),
    [risk, setRisk] = useState('All'),
    [query, setQuery] = useState('');
  const pop = useRef<HTMLDialogElement>(null);
  const [notifications, setNotifications] = useState<
      { id: number; case_id: string; event: string; state: string; ack: number | null }[]
    >([]),
    [noticeError, noticeFailed] = useState('');
  useEffect(() => {
    if (!token || menu !== 'Notifications') return;
    let active = true;
    request<typeof notifications>('/officer/notifications', { Authorization: 'Bearer ' + token })
      .then((n) => {
        if (active) {
          setNotifications(n);
          noticeFailed('');
        }
      })
      .catch((e) => {
        if (active) noticeFailed(errorText(e));
      });
    return () => {
      active = false;
    };
  }, [menu, token, revision]);
  useEffect(() => {
    const network = () => setOnline(navigator.onLine);
    window.addEventListener('online', network);
    window.addEventListener('offline', network);
    return () => {
      window.removeEventListener('online', network);
      window.removeEventListener('offline', network);
    };
  }, []);
  useEffect(() => {
    setDrawer(false);
    setMenu('');
    setRegion('All');
    setRisk('All');
    setQuery('');
  }, [section, demo]);
  useEffect(() => {
    if (menu) pop.current?.showModal();
    else pop.current?.close();
  }, [menu]);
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
        ((region === 'All' || category(r) === region) && (risk === 'All' || band(r) === risk))) &&
      (section !== 'updates' ||
        [r.incident_id, r.summary, category(r)].join(' ').toLowerCase().includes(query.trim().toLowerCase())),
  );
  const matched = visible.find((item) => item.incident_id === chosen || item.cases.includes(chosen || ''));
  const selected =
    matched ||
    (!chosen || section === 'map' || section === 'updates' ? [...visible].sort(compare)[0] : undefined);
  const r =
      selected && chosen && selected.cases.includes(chosen)
        ? { ...selected, cases: [chosen, ...selected.cases.filter((id) => id !== chosen)] }
        : selected,
    cid = r?.cases[0];
  const needsDetail =
    ['orchestrator', 'updates', 'map', 'overview'].includes(section) || (section === 'rooms' && !!chosen);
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
    sessionStorage.setItem('triveni-vera-exercise', JSON.stringify(all));
    setChanges(all);
  }
  const props =
    r && facts
      ? { r, rows: visible, facts, token, link, refresh, record, changes: changes[r.incident_id] || [] }
      : null;
  const route = (key: string) => (demo ? '#vera/' + key : '#' + key);
  const state = !online
    ? 'Offline'
    : demo
      ? 'Exercise online'
      : error
        ? 'Service degraded'
        : loading
          ? 'Syncing'
          : 'System online';
  const syncButton = (
    <button className="v-sync" aria-label="Refresh command center" onClick={refresh} disabled={loading}>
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
  return (
    <div className={'vera ' + (night ? 'v-dark' : '')}>
      <a
        className="v-skip"
        href="#v-content"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById('v-content')?.focus();
        }}
      >
        Skip to content
      </a>
      <header className="v-top">
        <button
          className="v-mobile-toggle"
          aria-label="Open command navigation"
          aria-expanded={drawer}
          onClick={() => setDrawer(!drawer)}
        >
          <Menu size={21} />
        </button>
        <a className="v-brand" href={link('overview')}>
          <span className="v-brand-icon">
            <Shield size={22} />
          </span>
          <div>
            <strong>
              TRIVENI AI <em>VERA</em>
            </strong>
            <span className="v-online">
              <i />
              {state}
            </span>
            <small>Voice Emergency Response Assistant · Sequenced Command Center</small>
          </div>
        </a>
        <nav className="v-top-tabs">
          <a aria-current="page" href={link('overview')}>
            Command Center
          </a>
          <a href="#report">Report issue (citizen)</a>
        </nav>
        <div className="v-top-actions">
          <button
            className="v-mode"
            onClick={() => {
              setNight(!night);
              localStorage.setItem('triveni-vera-mode', night ? 'light' : 'dark');
            }}
          >
            {night ? <Moon size={17} /> : <Sun size={17} />}
            <span>
              {night ? 'Dark' : 'Bright'} Mode<small>{night ? 'CHARCOAL' : 'WARM IVORY'}</small>
            </span>
          </button>
          <button className="v-notify" aria-label="Notifications" onClick={() => setMenu('Notifications')}>
            <Activity size={17} />
            {ready && <b>{rows.filter((r) => r.priority === 'P1' && r.status !== 'verified').length}</b>}
          </button>
          <button className="v-account" onClick={() => setMenu('Workspace profile')}>
            <span className="v-avatar">{demo ? 'EX' : staff?.identity.slice(0, 2).toUpperCase()}</span>
            <span>
              {demo ? 'Demo operator' : staff?.identity}
              <small>{demo ? 'Fictional exercise' : staff?.role + ' workspace'}</small>
            </span>
            <ChevronDown size={14} />
          </button>
        </div>
      </header>
      {drawer && (
        <button className="v-scrim" aria-label="Close command navigation" onClick={() => setDrawer(false)} />
      )}
      <aside className={'v-rail ' + (drawer ? 'open' : '')}>
        <nav aria-label="Command navigation">
          {sections.map(([key, label], i) => {
            const NavIcon = icons[i];
            return (
              <a
                key={key}
                aria-current={key === section ? 'page' : undefined}
                href={route(key)}
                onClick={() => setDrawer(false)}
              >
                <NavIcon size={16} />
                {label}
              </a>
            );
          })}
        </nav>
        <details className="v-more">
          <summary>
            More workspaces <ChevronDown size={13} />
          </summary>
          {[
            ['desk', 'Vibhag Connect'],
            ['command', 'Citizen complaints'],
            ['relay', 'RELAY Voice AI'],
            ['priority', 'SLA & escalations'],
            ['inspections', 'Quarterly inspection'],
            ['state', 'State governance'],
            ['evaluation', 'AI evaluation'],
            ['audit', 'Audit logs'],
            ['health', 'System health'],
            ['janvaani', 'JanVaani'],
            ['samman', 'Jan Samman'],
            ['jury', 'Jury demonstration'],
          ].map(([key, label]) => (
            <a key={key} href={'#' + key}>
              {label}
              <ChevronRight size={12} />
            </a>
          ))}
        </details>
        <div className="v-system">
          <small>System status</small>
          <strong>
            <i />
            {!online
              ? 'Offline'
              : demo
                ? 'Demonstration workspace'
                : error
                  ? 'Service degraded'
                  : 'Operations workspace'}
          </strong>
          <code>Last sync {sync ? new Date(sync * 1000).toLocaleTimeString() : '—'}</code>
          <svg viewBox="0 0 120 22" aria-hidden="true">
            <path d="M1 12h34l6-8 6 14 7-11 6 6h58" fill="none" stroke="currentColor" strokeWidth="1.6" />
          </svg>
          <button onClick={refresh}>
            <RefreshCw size={12} />
            Sync status
          </button>
        </div>
      </aside>
      <main className="v-main" id="v-content" tabIndex={-1} data-route={demo ? 'vera' : section}>
        {!online && (
          <p role="status">
            <WifiOff size={16} /> Offline · reconnect to sync.
          </p>
        )}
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
            {section === 'rooms' && (
              <button
                className="primary"
                disabled={!rows.length}
                onClick={() => setMenu('Launch video room')}
              >
                <Plus size={14} />
                Launch video room
              </button>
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
        {ready && (
          <>
            {section === 'overview' ? (
              <>
                <Overview rows={rows} link={link} />
                {r && (
                  <div className="v-columns">
                    <Panel title="Tactical response map" icon={MapPin}>
                      <Suspense>
                        <MapCanvas
                          rows={rows}
                          selected={r.incident_id}
                          onPick={(id) => (location.hash = link('map', id))}
                          token={token}
                        />
                      </Suspense>
                    </Panel>
                    {facts && <Timeline facts={facts} />}
                  </div>
                )}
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
                        setRisk('All');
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
        <footer className="v-foot">
          <span>
            <ShieldCheck size={14} />
            TRIVENI AI · {demo ? 'Isolated fictional exercise' : 'Authorized operations'}
          </span>
          <a href="tel:112">Emergency · 112</a>
          <a href="#home">
            Citizen portal <ArrowRight size={12} />
          </a>
        </footer>
      </main>
      <dialog ref={pop} onCancel={() => setMenu('')} onClose={() => setMenu('')} className="v-dialog">
        <header>
          <h2>{menu}</h2>
          <button aria-label="Close dialog" onClick={() => setMenu('')}>
            <X size={17} />
          </button>
        </header>
        {menu === 'Notifications' && token ? (
          <>
            <p>Department notifications</p>
            {notifications.map((n) => (
              <div key={n.id}>
                <a href={link('orchestrator', n.case_id)} onClick={() => setMenu('')}>
                  {titleCase(n.event)} · {n.case_id}
                </a>
                <small>{titleCase(n.state)}</small>
                <button
                  disabled={!!n.ack}
                  onClick={() =>
                    void request(
                      '/officer/notifications/' + n.id + '/ack',
                      { Authorization: 'Bearer ' + token },
                      {},
                    )
                      .then(refresh)
                      .catch((e) => noticeFailed(errorText(e)))
                  }
                >
                  {n.ack ? 'Acknowledged' : 'Acknowledge'}
                </button>
              </div>
            ))}
            {!notifications.length && <p>No notifications loaded.</p>}
            {noticeError && <p role="alert">{noticeError}</p>}
          </>
        ) : menu === 'Notifications' ? (
          <>
            <p>
              <Bell size={16} /> Critical incidents awaiting review
            </p>
            {rows
              .filter((r) => r.priority === 'P1' && r.status !== 'verified')
              .map((item) => (
                <a
                  key={item.incident_id}
                  onClick={() => setMenu('')}
                  href={link('orchestrator', item.incident_id)}
                >
                  {item.incident_id} · {category(item)} →
                </a>
              ))}
            {!rows.some((r) => r.priority === 'P1' && r.status !== 'verified') && (
              <p>No open critical incidents.</p>
            )}
          </>
        ) : menu === 'Launch video room' ? (
          rows.map((item) => (
            <a href={link('rooms', item.incident_id)} onClick={() => setMenu('')} key={item.incident_id}>
              <Video size={15} />
              {category(item)} · {item.incident_id}
            </a>
          ))
        ) : (
          <>
            <p>
              <CheckCheck size={16} />
              {demo ? 'Fictional exercise · private to this browser tab' : staff?.identity}
            </p>
            <a href="#home">Citizen services</a>
            {demo ? (
              <a href="#overview">Sign in to the operational workspace</a>
            ) : (
              <button onClick={onLogout}>Sign out</button>
            )}
          </>
        )}
      </dialog>
    </div>
  );
}
