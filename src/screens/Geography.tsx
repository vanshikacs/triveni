import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { latLng } from 'leaflet';
import {
  Building2,
  ChevronUp,
  Flame,
  LocateFixed,
  MapPin,
  MapPinned,
  RefreshCw,
  Scan,
  SlidersHorizontal,
} from 'lucide-react';
import VeraMap from './VeraMap';
import { headersFor, pathFor, receipts, request } from '../lib/live';
import { human } from '../lib/workflow';
import { useInterface, words } from '../lib/interface';
import {
  breakdown,
  defaultHeat,
  levels,
  metres,
  officeKey,
  type Focus,
  type GeoOverlay,
  type HeatMode,
  type MapLayer,
  type MapPoint,
  type Office,
  type Position,
  type Snapshot,
} from '../lib/geography';
import { IncidentDetail, OfficeDetail } from './MapDetails';
import './geography.css';

const layers = [
  ['Incidents', MapPin],
  ['Heatmap', Flame],
  ['Departments', Building2],
] as const;
const categories = [
  'accident',
  'medical emergency',
  'fire',
  'health',
  'police',
  'disaster',
  'water',
  'power',
  'streetlight',
  'road',
  'sanitation',
  'municipal',
  'education',
  'anganwadi',
  'other',
];
const modes: Record<HeatMode, string> = {
  incidents: 'Each distinct incident contributes once.',
  complaints: 'Each linked complaint contributes to report volume.',
  severity:
    'Each incident is weighted by its assessed severity. Unassessed incidents have the lowest weight.',
};
const blank: Snapshot = { points: [], unlocated: [], hotspots: [], resources: [], districts: [], as_of: 0 };
function calendar(period: string, from: string, to: string) {
  const now = new Date(),
    day = new Date(now.getTime() + 330 * 60000),
    iso = (v: Date) => v.toISOString().slice(0, 10),
    today = iso(day);
  if (period === 'custom') return { start: from, end: to };
  if (period === 'quarter')
    return {
      start: iso(new Date(Date.UTC(day.getUTCFullYear(), 3 * Math.floor(day.getUTCMonth() / 3), 1))),
      end: today,
    };
  if (period === 'all') return { start: '', end: '' };
  day.setUTCDate(day.getUTCDate() - (Number(period) - 1));
  return { start: iso(day), end: today };
}
function pointsFor(rows: MapPoint[]) {
  return rows.flatMap((p) => (p.pin ? [p.pin] : []));
}
export default function Geography({
  token,
  initial,
  exercise = false,
  embedded = false,
  onCaseChange,
  refreshVersion = 0,
}: {
  token?: string;
  initial?: string;
  exercise?: boolean;
  embedded?: boolean;
  onCaseChange?: (caseId: string | null) => void;
  refreshVersion?: number;
}) {
  const { locale, staff } = useInterface(),
    t = (en: string, hi: string) => words(locale, en, hi);
  const [layer, setLayer] = useState<MapLayer>('Incidents'),
    [district, area] = useState(''),
    [category, issue] = useState(''),
    [severity, priority] = useState('');
  const [lifecycle, stage] = useState('active'),
    [period, periodTo] = useState('all'),
    [from, setFrom] = useState(''),
    [to, setTo] = useState('');
  const [mine, setMine] = useState(false),
    [assigned, setAssigned] = useState(false),
    [overdue, setOverdue] = useState(false);
  const [mode, setMode] = useState<HeatMode>('incidents'),
    [heat, adjust] = useState(defaultHeat);
  const [selection, select] = useState(initial || ''),
    [officeId, chooseOffice] = useState(''),
    [search, searchFor] = useState(''),
    [kind, kindOf] = useState(''),
    [locality, local] = useState('');
  const [origin, locate] = useState<Position | null>(null),
    [picking, pinMode] = useState(false),
    [gpsMsg, gpsStatus] = useState('');
  const [cluster, setCluster] = useState<{ ids: string[]; counts: Record<string, number> } | null>(null),
    [focus, setFocus] = useState<Focus | null>(null);
  const [drawer, expand] = useState(true),
    [retry, refresh] = useState(0),
    [walletVersion, reread] = useState(0);
  const [loaded, save] = useState<{ key: string; data: Snapshot } | null>(null),
    [error, fail] = useState(''),
    [busy, loading] = useState(false);
  const wallet = useMemo(
    () =>
      token
        ? []
        : receipts().map((r) => ({ case_id: pathFor(r).slice(7), token: headersFor(r)['X-Case-Token'] })),
    [token, walletVersion, exercise],
  );
  const dates = calendar(period, from, to),
    query = new URLSearchParams({
      district,
      category,
      severity,
      lifecycle,
      mine: String(mine),
      assigned: String(assigned),
      overdue: String(overdue),
    });
  if (initial) query.set('focus_case', initial);
  if (dates.start) query.set('start', dates.start);
  if (dates.end) query.set('end', dates.end);
  const params = query.toString(),
    identity = JSON.stringify([token, wallet, params]),
    invalid = period === 'custom' && (!from || !to || from > to);
  const snap = loaded?.key === identity && !invalid ? loaded.data : blank;
  const focusOn = useCallback((points: Position[], zoom = 15) => {
    setFocus((v) => ({ key: (v?.key || 0) + 1, points, zoom }));
  }, []);
  useEffect(() => {
    const update = () => reread((n) => n + 1);
    window.addEventListener('triveni-account', update);
    return () => window.removeEventListener('triveni-account', update);
  }, []);
  useEffect(() => {
    if (invalid) {
      loading(false);
      return;
    }
    const abort = new AbortController();
    let pending = false;
    async function load() {
      if (pending) return;
      pending = true;
      loading(true);
      try {
        const data = await request<Snapshot>(
          '/geography?' + params,
          token ? { Authorization: 'Bearer ' + token } : {},
          wallet.length ? { receipts: wallet } : undefined,
          abort.signal,
        );
        if (!abort.signal.aborted) {
          save((old) =>
            old?.key === identity &&
            JSON.stringify({ ...old.data, as_of: 0 }) === JSON.stringify({ ...data, as_of: 0 })
              ? old
              : { key: identity, data },
          );
          fail('');
        }
      } catch {
        if (!abort.signal.aborted) {
          save(null);
          fail('Map records could not be loaded. Use Refresh to try again.');
        }
      } finally {
        pending = false;
        if (!abort.signal.aborted) loading(false);
      }
    }
    fail('');
    void load();
    const timer = setInterval(load, 30000);
    window.addEventListener('focus', load);
    window.addEventListener('triveni-record-updated', load);
    return () => {
      abort.abort();
      clearInterval(timer);
      window.removeEventListener('focus', load);
      window.removeEventListener('triveni-record-updated', load);
    };
  }, [params, token, wallet, retry, identity, invalid, refreshVersion]);
  const all = useMemo(() => [...snap.points, ...snap.unlocated], [snap]);
  const selected =
    all.find((p) => p.incident_id === selection || p.case_ids?.includes(selection)) ||
    all.find((p) => p.receipt === selection) ||
    (!selection ? all.find((p) => p.receipt && p.pin) : undefined);
  const receiptId = selected?.receipt,
    proof = wallet.find((w) => w.case_id === receiptId)?.token;
  const caseId = selected?.case_ids?.includes(selection) ? selection : selected?.case_id || null;
  useEffect(() => { onCaseChange?.(caseId); }, [caseId, onCaseChange]);
  const base = origin || selected?.pin || null;
  const offices = useMemo(
    () =>
      snap.resources
        .filter(
          (o) =>
            (!kind || o.kind === kind) &&
            (!locality || o.locality === locality) &&
            (!search || o.name.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase())),
        )
        .map((o) => ({
          office: o,
          distance: base ? latLng(base.lat, base.lon).distanceTo([o.lat, o.lon]) : undefined,
        }))
        .sort((a, b) => (a.distance ?? 0) - (b.distance ?? 0) || a.office.name.localeCompare(b.office.name)),
    [snap.resources, kind, locality, search, base],
  );
  const visibleOffices = useMemo(() => offices.map((o) => o.office), [offices]);
  const selectedOffice = offices.find((o) => officeKey(o.office) === officeId);
  function choose(o: Office) {
    chooseOffice(officeKey(o));
    focusOn([o], 16);
    expand(true);
  }
  function showOffice(o: Office) {
    setLayer('Departments');
    searchFor('');
    kindOf('');
    local('');
    choose(o);
  }
  function choosePoint(p: MapPoint) {
    select(p.case_id || p.incident_id);
    setCluster(null);
    expand(true);
    focusOn([...(p.pin ? [p.pin] : []), ...(p.offices || [])]);
  }
  function centre() {
    focusOn(
      layer === 'Departments' ? visibleOffices : pointsFor(layer === 'Heatmap' ? snap.hotspots : snap.points),
    );
  }
  const framed = useRef('');
  useEffect(() => {
    if (snap === blank) return;
    const key = identity + layer + (initial || '');
    if (framed.current === key) return;
    framed.current = key;
    if (layer === 'Departments' && selectedOffice) focusOn([selectedOffice.office], 16);
    else if (layer === 'Incidents' && selected?.pin) focusOn([selected.pin, ...(selected.offices || [])]);
    else focusOn(layer === 'Departments' ? visibleOffices : pointsFor(snap.points));
  }, [snap, identity, layer, initial, selected, selectedOffice, visibleOffices, focusOn]);
  useEffect(() => {
    select(initial || '');
  }, [initial]);
  const onOffice = useCallback(
    (key: string) => {
      const office =
        snap.resources.find((o) => officeKey(o) === key) ||
        selected?.offices?.find((o) => officeKey(o) === key);
      if (office) {
        if (layer !== 'Departments') {
          setLayer('Departments');
          searchFor('');
          kindOf('');
          local('');
        }
        chooseOffice(key);
        expand(true);
        focusOn([office], 16);
      }
    },
    [snap.resources, selected, focusOn, layer],
  );
  const onCluster = useCallback((ids: string[], counts: Record<string, number>) => {
    setCluster({ ids, counts });
    expand(true);
  }, []);
  const geo = useMemo<GeoOverlay>(
    () => ({
      layer,
      mode,
      heat,
      resources:
        layer === 'Departments' ? visibleOffices : layer === 'Incidents' ? selected?.offices || [] : [],
      origin: layer === 'Departments' ? base : origin,
      chosenOffice: officeId,
      focus,
      onOffice,
      onCluster,
    }),
    [layer, mode, heat, visibleOffices, selected, base, origin, officeId, focus, onOffice, onCluster],
  );
  function reset() {
    area('');
    issue('');
    priority('');
    stage('active');
    periodTo('all');
    setFrom('');
    setTo('');
    setMine(false);
    setAssigned(false);
    setOverdue(false);
    setCluster(null);
    select('');
  }
  function resetSearch() {
    searchFor('');
    kindOf('');
    local('');
    chooseOffice('');
    locate(null);
    gpsStatus('');
    pinMode(false);
  }
  function useGPS() {
    if (!navigator.geolocation) {
      gpsStatus('Location unavailable. Select an area or choose a map pin.');
      return;
    }
    gpsStatus('Requesting device location…');
    pinMode(false);
    navigator.geolocation.getCurrentPosition(
      (p) => {
        const pos = { lat: p.coords.latitude, lon: p.coords.longitude };
        locate(pos);
        focusOn([pos], 14);
        gpsStatus('Using your device location.');
      },
      () => gpsStatus('Location unavailable. Select an area or choose a map pin.'),
      { timeout: 10000, maximumAge: 60000 },
    );
  }
  function tab(l: MapLayer) {
    setLayer(l);
    pinMode(false);
    setCluster(null);
    expand(true);
  }
  const count = snap.points.reduce((s, p) => s + p.incident_count, 0),
    volume = snap.points.reduce((s, p) => s + p.complaint_count, 0);
  const onPick = (id: string) => {
    const p = snap.points.find((v) => v.incident_id === id);
    if (p) choosePoint(p);
  };
  const districtOptions = loaded?.data.districts || [];
  const yearMonth = dates.start || calendar('1', '', '').start;
  const quarter = yearMonth.slice(0, 4) + '-Q' + Math.ceil(Number(yearMonth.slice(5, 7)) / 3);
  const Heading = embedded ? 'h2' : 'h1';
  return (
    <section className="geo-workspace panel map-atlas" aria-label={t('Incident Map', 'घटना मानचित्र')}>
      <header className="atlas-head">
        <MapPinned size={30} />
        <div>
          <Heading>{t('Incident Map', 'घटना मानचित्र')}</Heading>
          <p>
            {district || 'Uttar Pradesh'} ·{' '}
            {token ? 'Department workspace' : t('Citizen services', 'नागरिक सेवाएँ')}
          </p>
        </div>
        <button className="map-tool refresh-map" onClick={() => refresh((v) => v + 1)}>
          <RefreshCw size={16} /> Refresh
        </button>
      </header>
      <div className="geo-toolbar">
        <nav className="context-tabs" aria-label="Map layers">
          {layers.map(([l, Icon], i) => (
            <button key={l} aria-pressed={l === layer} onClick={() => tab(l)}>
              <Icon size={16} />
              {t(l, ['घटनाएँ', 'हीटमैप', 'विभाग'][i])}
            </button>
          ))}
        </nav>
        <label className="map-district">
          <span>District</span>
          <select
            aria-label="District"
            value={district}
            onChange={(e) => {
              area(e.target.value);
              local('');
              chooseOffice('');
            }}
          >
            <option value="">All districts</option>
            {districtOptions.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
      </div>
      {layer !== 'Departments' && (
        <details className="map-filters">
          <summary>
            <SlidersHorizontal size={15} /> Filters
          </summary>
          <div className="geo-filters">
            {!token && (
              <label>
                Incident visibility
                <select value={mine ? 'mine' : 'all'} onChange={(e) => setMine(e.target.value === 'mine')}>
                  <option value="all">All visible incidents</option>
                  <option value="mine">My complaints</option>
                </select>
              </label>
            )}
            <label>
              Issue category
              <select value={category} onChange={(e) => issue(e.target.value)}>
                <option value="">All categories</option>
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {human(c)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Severity
              <select aria-label="Severity" value={severity} onChange={(e) => priority(e.target.value)}>
                <option value="">All severities</option>
                {Object.entries(levels).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Lifecycle
              <select value={lifecycle} onChange={(e) => stage(e.target.value)}>
                <option value="active">Active incidents</option>
                <option value="history">Historical incidents</option>
                <option value="all">Active and historical</option>
              </select>
            </label>
            <label>
              Reporting period
              <select value={period} onChange={(e) => periodTo(e.target.value)}>
                {Object.entries({
                  all: 'Any date',
                  '1': 'Today',
                  '7': 'Last seven days',
                  '30': 'Last thirty days',
                  quarter: 'Current quarter',
                  custom: 'Custom date range',
                }).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            {period === 'custom' && (
              <>
                <label>
                  Start date
                  <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
                </label>
                <label>
                  End date
                  <input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
                </label>
              </>
            )}
            {token && (
              <>
                <label className="map-check">
                  <input type="checkbox" checked={assigned} onChange={(e) => setAssigned(e.target.checked)} />
                  Assigned incidents
                </label>
                <label className="map-check">
                  <input type="checkbox" checked={overdue} onChange={(e) => setOverdue(e.target.checked)} />
                  Overdue review
                </label>
              </>
            )}
            <button className="map-tool" onClick={reset}>
              Reset filters
            </button>
          </div>
        </details>
      )}
      {layer === 'Departments' && (
        <div className="geo-filters directory-filters">
          <label>
            Search departments
            <input
              type="search"
              value={search}
              placeholder="Office name"
              onChange={(e) => searchFor(e.target.value)}
            />
          </label>
          <label>
            Office category
            <select value={kind} onChange={(e) => kindOf(e.target.value)}>
              <option value="">All services</option>
              {[...new Set(snap.resources.map((o) => o.kind))].sort().map((k) => (
                <option key={k} value={k}>
                  {human(k)}
                </option>
              ))}
            </select>
          </label>
          <label>
            Locality
            <select value={locality} onChange={(e) => local(e.target.value)}>
              <option value="">All localities</option>
              {[...new Set(snap.resources.map((o) => o.locality))].sort().map((l) => (
                <option key={l}>{l}</option>
              ))}
            </select>
          </label>
          <button className="map-tool" onClick={resetSearch}>
            Reset search
          </button>
        </div>
      )}
      <div className="atlas-meta">
        <strong>
          {layer === 'Departments'
            ? offices.length + ' listed office' + (offices.length === 1 ? '' : 's')
            : count +
              ' distinct incident' +
              (count === 1 ? '' : 's') +
              ' · ' +
              volume +
              ' complaint' +
              (volume === 1 ? '' : 's')}
        </strong>
        <div>
          <button className="map-tool" onClick={centre}>
            <Scan size={15} />
            Recenter
          </button>
          <button className="map-tool" onClick={useGPS}>
            <LocateFixed size={15} />
            My location
          </button>
          {layer === 'Departments' && (
            <button
              aria-pressed={picking}
              className="map-tool"
              onClick={() => {
                pinMode(!picking);
                gpsStatus(picking ? '' : 'Select a position on the street map.');
              }}
            >
              Choose a pin
            </button>
          )}
        </div>
      </div>
      {(gpsMsg || invalid || error || busy) && (
        <p className="map-notice" role="status">
          {invalid
            ? 'Choose a valid start and end date.'
            : error || gpsMsg || (busy ? 'Loading map records…' : '')}
        </p>
      )}
      <div className="atlas-layout">
        <div className="atlas-map">
          <VeraMap
            ownerView={!exercise && (!!token || wallet.length > 0)}
            rows={snap.points}
            selected={layer === 'Incidents' ? selected?.incident_id || '' : ''}
            onPick={onPick}
            geo={geo}
            onLocationPick={
              picking
                ? (lat, lon) => {
                    locate({ lat, lon });
                    pinMode(false);
                    gpsStatus('Distances use your selected pin.');
                  }
                : undefined
            }
          />
          {layer === 'Incidents' ? (
            <div className="geo-legend">
              {Object.entries(levels)
                .slice(0, 4)
                .map(([k, v]) => (
                  <span className={k} key={k}>
                    {v}
                  </span>
                ))}
              <small>Dashed lines show straight-line distance.</small>
            </div>
          ) : layer === 'Heatmap' ? (
            <div className="density-key">
              Low density <i /> Very high density
            </div>
          ) : (
            <div className="office-legend">
              {[...new Set(visibleOffices.map((o) => o.kind))].map((k) => (
                <span key={k} className={'facility-' + k}>
                  {human(k)}
                </span>
              ))}
            </div>
          )}
          {!token && layer !== 'Departments' && (
            <small>
              Public areas group at least three distinct routine civic incidents. Your saved receipts can show
              exact pins.
            </small>
          )}
        </div>
        <aside className={'atlas-drawer ' + (drawer ? 'expanded' : '')}>
          <button className="drawer-handle" aria-expanded={drawer} onClick={() => expand(!drawer)}>
            <ChevronUp size={16} />
            {layer === 'Incidents'
              ? 'Incident details'
              : layer === 'Departments'
                ? 'Office directory'
                : 'Hotspot details'}
          </button>
          <div className="drawer-content">
            {layer === 'Incidents' && (
              <>
                {cluster && (
                  <section>
                    <h2>Selected cluster</h2>
                    <p>{breakdown(cluster.counts)}</p>
                    {all
                      .filter((r) => cluster.ids.includes(r.incident_id))
                      .map((p) => (
                        <button className="geo-row" key={p.incident_id} onClick={() => choosePoint(p)}>
                          {human(p.map_category || p.category)} · {p.area}
                        </button>
                      ))}
                  </section>
                )}
                {selected && (
                  <IncidentDetail
                    point={selected}
                    proof={proof}
                    caseId={caseId}
                    token={token}
                    onOffice={showOffice}
                  />
                )}
                <h2>Incident list</h2>
                {all.map((p) => (
                  <button
                    className="geo-row"
                    key={p.incident_id}
                    aria-pressed={p === selected}
                    onClick={() => choosePoint(p)}
                  >
                    <strong>
                      {human(p.map_category || p.category)} · {p.area || 'Area pending'}
                    </strong>
                    <span>
                      {p.incident_count} {p.incident_count === 1 ? 'incident' : 'incidents'} ·{' '}
                      {levels[p.priority] || 'Unassessed'}
                      {p.receipt ? ' · My complaint' : ''}
                      {!p.pin ? ' · No pin' : ''}
                    </span>
                  </button>
                ))}
                {!busy && !snap.points.length && <p>No mappable incidents for these filters.</p>}
                {initial && !selected && lifecycle === 'active' && snap !== blank && (
                  <p>This receipt is outside the current selection. <button className="map-inline" onClick={() => stage('history')}>View historical incidents</button></p>
                )}
              </>
            )}
            {layer === 'Heatmap' && (
              <>
                <h2>Heatmap adjustments</h2>
                <label>
                  Density measure
                  <select value={mode} onChange={(e) => setMode(e.target.value as HeatMode)}>
                    <option value="incidents">Incident density</option>
                    <option value="complaints">Complaint volume</option>
                    <option value="severity">Severity-weighted</option>
                  </select>
                </label>
                <p>{modes[mode]}</p>
                {(Object.keys(defaultHeat) as (keyof typeof defaultHeat)[]).map((k) => (
                  <label className="heat-slider" key={k}>
                    <span>
                      {human(k)}{' '}
                      <output>
                        {heat[k]}
                        {k === 'radius' ? ' px' : '%'}
                      </output>
                    </span>
                    <input
                      type="range"
                      aria-label={human(k)}
                      min={k === 'threshold' ? 0 : k === 'radius' ? 14 : k === 'opacity' ? 10 : 25}
                      max={k === 'radius' ? 110 : k === 'intensity' ? 220 : k === 'threshold' ? 65 : 100}
                      value={heat[k]}
                      onChange={(e) => adjust((v) => ({ ...v, [k]: Number(e.target.value) }))}
                    />
                  </label>
                ))}
                <button className="map-tool" onClick={() => adjust(defaultHeat)}>
                  Reset adjustments
                </button>
                <h2>Identified hotspots</h2>
                <small>
                  Distinct incidents per approximate 2 km grid cell. Moderate starts at 3, high at 6 and very
                  high at 10.
                </small>
                {snap.hotspots.map((p) => (
                  <button className="geo-row" key={p.incident_id} onClick={() => focusOn([p.pin!], 14)}>
                    <strong>
                      {p.area} · {p.density} density
                    </strong>
                    <span>
                      {p.incident_count} incidents · {p.complaint_count} complaints · {p.active_count} active
                    </span>
                    <small>
                      Most frequent · {human(p.category)} ({p.category_counts[p.category]})
                    </small>
                  </button>
                ))}
                {!snap.hotspots.length && <p>No hotspots for these filters.</p>}
                {staff && token && (
                  <a href={'#inspections/' + quarter}>Quarterly root-cause analysis · {quarter}</a>
                )}
              </>
            )}
            {layer === 'Departments' && (
              <>
                <h2>Find departments</h2>
                <p>
                  {base
                    ? 'Offices ordered by straight-line distance from ' +
                      (origin ? 'your selected location.' : 'the selected incident.')
                    : 'Choose a map pin or use My location to sort offices by distance.'}
                </p>
                <button
                  className="map-tool"
                  disabled={!base || !offices.length}
                  onClick={() => choose(offices[0].office)}
                >
                  Find nearest listed office
                </button>
                {selectedOffice && (
                  <OfficeDetail office={selectedOffice.office} distance={selectedOffice.distance} />
                )}
                {offices.map(({ office: o, distance }) => (
                  <button
                    className="geo-row"
                    key={officeKey(o)}
                    aria-pressed={officeKey(o) === officeId}
                    onClick={() => choose(o)}
                  >
                    <strong>{o.name}</strong>
                    <span>
                      {human(o.kind)} · {o.locality}
                      {distance != null ? ' · ' + metres(distance) : ''}
                    </span>
                    {o.demonstration && <small>Fictional office</small>}
                  </button>
                ))}
                {!offices.length && <p>No listed offices match this area and search.</p>}
                <small>
                  Proximity describes distance. Department responsibility comes from the complaint assignment.
                </small>
              </>
            )}
          </div>
        </aside>
      </div>
    </section>
  );
}
