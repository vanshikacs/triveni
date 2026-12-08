import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import './vera.css';
import { Layers, MapPin } from 'lucide-react';
import { category, type Incident } from '../lib/vera';
import { request } from '../lib/live';
import { drawDensity } from '../lib/mapDensity';
import {
  breakdown,
  metres,
  officeKey,
  severityWeights,
  type GeoOverlay,
  type Position,
} from '../lib/geography';

type PinRow = Pick<Incident, 'incident_id' | 'pin' | 'category' | 'map_category' | 'priority'> & {
  incident_count?: number;
  complaint_count?: number;
  severity_counts?: Record<string, number>;
};
type Resource = Position & { name: string; kind: string };
type Overlays = {
  satellite: string | null;
  attribution: string;
  resources: Resource[];
  responders: (Position & { actor: string; expires: number })[];
};
const symbols: Record<string, string> = {
  accident: '↯',
  'medical emergency': '✚',
  health: '✚',
  fire: '♨',
  road: '≋',
  water: '≈',
  power: 'ϟ',
  sanitation: '♲',
  streetlight: '☼',
  education: '▤',
  anganwadi: '✿',
  disaster: '▲',
  police: '◆',
  municipal: '▦',
  other: '●',
};
const officeSymbols: Record<string, string> = {
  police: 'P',
  hospital: 'H',
  fire: 'F',
  water: 'W',
  power: 'E',
  electricity: 'E',
  road: 'R',
  sanitation: 'S',
  municipal: 'M',
};
const xy = (p: Position): L.LatLngTuple => [p.lat, p.lon];
function label(value: string) {
  const el = document.createElement('span');
  el.textContent = value;
  return el;
}
function fit(map: L.Map, points: Position[], zoom = 15) {
  if (points.length)
    map.fitBounds(L.latLngBounds(points.map(xy)), { padding: [46, 42], maxZoom: zoom, animate: false });
}
function renderIncidents(
  map: L.Map,
  group: L.LayerGroup,
  rows: PinRow[],
  selected: string,
  pick: (id: string) => void,
  geo?: GeoOverlay,
) {
  const bins = new Map<string, PinRow[]>();
  const stacks = new Map<string, PinRow[]>();
  const offsets = new Map<string, L.Point>();
  for (const r of rows) {
    if (!r.pin) continue;
    const p = map.project(xy(r.pin), map.getZoom());
    const key =
      r.incident_id === selected || map.getZoom() >= 18
        ? r.incident_id
        : Math.floor(p.x / 48) + ',' + Math.floor(p.y / 48);
    const bin = bins.get(key) || [];
    bin.push(r);
    bins.set(key, bin);
    if (map.getZoom() >= 18) {
      const cell = Math.floor(p.x / 24) + ',' + Math.floor(p.y / 24);
      const stack = stacks.get(cell) || [];
      stack.push(r);
      stacks.set(cell, stack);
    }
  }
  // At coincident reports, separate the icons and keep a leader at each recorded pin.
  for (const stack of stacks.values())
    if (stack.length > 1)
      stack.forEach((r, i) => {
        const angle = (2 * Math.PI * i) / stack.length,
          radius = Math.max(22, stack.length * 5);
        offsets.set(r.incident_id, L.point(radius * Math.cos(angle), radius * Math.sin(angle)));
      });
  for (const bin of bins.values()) {
    const first = bin[0],
      coords = bin.map((r) => xy(r.pin!)),
      centre = L.latLngBounds(coords).getCenter();
    const counts: Record<string, number> = {};
    for (const r of bin)
      for (const [k, n] of Object.entries(r.severity_counts || { [r.priority]: r.incident_count || 1 }))
        counts[k] = (counts[k] || 0) + n;
    const count = Object.values(counts).reduce((a, b) => a + b, 0),
      level = Object.keys(counts).sort()[0];
    const clustered = count > 1,
      chosen = first.incident_id === selected,
      type = category(first);
    const title = clustered ? count + ' incidents · ' + breakdown(counts) : type + ' · ' + first.incident_id;
    const icon = L.divIcon({
      className: 'vera-marker ' + (clustered ? 'geo-cluster ' : '') + (chosen ? 'chosen ' : '') + level,
      html: clustered ? String(count) : symbols[type.toLowerCase()] || '●',
      iconSize: clustered || chosen ? [32, 32] : [26, 26],
    });
    const offset = offsets.get(first.incident_id);
    const position = offset ? map.layerPointToLatLng(map.latLngToLayerPoint(centre).add(offset)) : centre;
    if (offset)
      L.polyline([centre, position], { weight: 1, color: '#735d63', interactive: false }).addTo(group);
    const marker = L.marker(position, { icon, title, alt: title, zIndexOffset: chosen ? 600 : 0 }).addTo(
      group,
    );
    marker.bindTooltip(label(title), { permanent: chosen && !clustered, direction: 'top', offset: [0, -14] });
    marker.on('click', () => {
      if (clustered && bin.length > 1) {
        geo?.onCluster(
          bin.map((r) => r.incident_id),
          counts,
        );
        map.setView(centre, Math.min(18, map.getZoom() + 2), { animate: false });
      } else pick(first.incident_id);
    });
    if (chosen && first.pin?.accuracy_m && !geo)
      L.circle(centre, { radius: first.pin.accuracy_m, color: '#9a1b44', weight: 1 })
        .bindTooltip('Reported GPS accuracy')
        .addTo(group);
  }
}

export default function VeraMap({
  rows,
  selected,
  onPick,
  onLocationPick,
  token,
  caseId,
  ownerView = false,
  roadLine,
  geo,
}: {
  rows: PinRow[];
  selected: string;
  onPick: (id: string) => void;
  onLocationPick?: (lat: number, lon: number) => void;
  token?: string;
  caseId?: string;
  ownerView?: boolean;
  roadLine?: L.LatLngTuple[];
  geo?: GeoOverlay;
}) {
  const host = useRef<HTMLDivElement>(null),
    pick = useRef(onPick),
    place = useRef(onLocationPick);
  useEffect(() => {
    pick.current = onPick;
    place.current = onLocationPick;
  }, [onPick, onLocationPick]);
  const [enabled, enable] = useState(!token && !ownerView),
    [map, setMap] = useState<L.Map | null>(null);
  const [satellite, setSatellite] = useState(false),
    [unavailable, setUnavailable] = useState(false),
    [attempt, retry] = useState(0);
  const [overlays, setOverlays] = useState<Overlays | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    if (!token) return;
    const abort = new AbortController();
    async function load() {
      try {
        const data = await request<Overlays>(
          caseId ? '/officer/cases/' + caseId + '/response' : '/officer/tactical',
          { Authorization: 'Bearer ' + token },
          undefined,
          abort.signal,
        );
        if (!abort.signal.aborted) {
          setOverlays(data);
          setError('');
        }
      } catch {
        if (!abort.signal.aborted) {
          setOverlays(null);
          setError('Resource overlays unavailable');
        }
      }
    }
    void load();
    const timer = setInterval(load, 20000);
    return () => {
      abort.abort();
      clearInterval(timer);
    };
  }, [token, caseId]);
  useEffect(() => {
    if (!enabled || !host.current) return;
    const instance = L.map(host.current, {
      scrollWheelZoom: false,
      zoomAnimation: false,
      markerZoomAnimation: false,
      fadeAnimation: false,
      trackResize: false,
    }).setView([26.85, 80.95], 10);
    instance.on('click', (e) => place.current?.(e.latlng.lat, e.latlng.lng));
    const observer = new ResizeObserver(() => instance.invalidateSize({ pan: false }));
    observer.observe(host.current);
    setMap(instance);
    return () => {
      observer.disconnect();
      instance.remove();
    };
  }, [enabled]);
  const imagery = satellite ? overlays?.satellite : null,
    credit = imagery ? overlays?.attribution : null;
  useEffect(() => {
    if (!map) return;
    setUnavailable(false);
    const tiles = L.tileLayer(
      imagery || import.meta.env.VITE_OSM_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      {
        maxZoom: 19,
        referrerPolicy: 'strict-origin-when-cross-origin',
        attribution:
          credit || '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      },
    );
    let failed = false;
    tiles
      .on('loading', () => {
        failed = false;
      })
      .on('tileerror', () => {
        failed = true;
        setUnavailable(true);
      })
      .on('load', () => setUnavailable(failed))
      .addTo(map);
    return () => {
      tiles.remove();
      tiles.off();
    };
  }, [map, imagery, credit, attempt]);
  useEffect(() => {
    if (!map) return;
    const group = L.layerGroup().addTo(map),
      markers = L.layerGroup().addTo(group);
    const focus = rows.find((r) => r.incident_id === selected)?.pin;
    const render = () => {
      markers.clearLayers();
      if (!geo || geo.layer === 'Incidents')
        renderIncidents(map, markers, rows, selected, (id) => pick.current(id), geo);
    };
    render();
    map.on('zoomend', render);
    const density =
      geo?.layer === 'Heatmap'
        ? drawDensity(
            map,
            rows.flatMap((r) =>
              r.pin
                ? [
                    {
                      ...r.pin,
                      weight:
                        geo.mode === 'complaints'
                          ? r.complaint_count || 1
                          : geo.mode === 'severity'
                            ? Object.entries(r.severity_counts || { [r.priority]: 1 }).reduce(
                                (v, [k, n]) => v + n * (severityWeights[k] || 1),
                                0,
                              )
                            : r.incident_count || 1,
                    },
                  ]
                : [],
            ),
            geo.heat,
          )
        : null;
    if (geo) {
      if (geo.layer !== 'Heatmap')
        for (const office of geo.resources) {
          const key = officeKey(office),
            chosen = geo.chosenOffice === key;
          const title = office.name + (office.demonstration ? ' · fictional office' : '');
          const icon = L.divIcon({
            className:
              'geo-facility facility-' +
              (office.kind in officeSymbols ? office.kind : 'other') +
              ' ' +
              (office.role || '') +
              (chosen ? ' chosen' : ''),
            html: officeSymbols[office.kind] || '◆',
            iconSize: [30, 30],
          });
          L.marker(xy(office), { icon, title, alt: title, zIndexOffset: chosen ? 500 : 0 })
            .bindTooltip(label(title), {
              permanent: chosen || !!office.role,
              direction: 'bottom',
              offset: [0, 13],
            })
            .on('click', () => geo.onOffice(key))
            .addTo(group);
          if (geo.layer === 'Incidents' && focus && office.distance_m != null) {
            L.polyline([xy(focus), xy(office)], {
              dashArray: office.role === 'supporting' ? '2 6' : '7 6',
              color: office.role === 'supporting' ? '#36667d' : '#800020',
              weight: 3,
            })
              .bindTooltip(label(metres(office.distance_m) + ' · straight-line'), {
                permanent: true,
                direction: 'center',
                className: 'map-distance-label',
              })
              .addTo(group);
          }
        }
      if (geo.origin)
        L.circleMarker(xy(geo.origin), { radius: 7, fillOpacity: 1, color: '#215889' })
          .bindTooltip('Selected location')
          .addTo(group);
    } else {
      if (!token && !ownerView && focus) {
        L.circle(xy(focus), { radius: 250, color: '#ae3659', weight: 1, dashArray: '4 5', fillOpacity: 0.08 })
          .bindTooltip('Illustrative 250 m exercise perimeter')
          .addTo(group);
        for (const [title, dy, dx, color] of [
          ['Primary · exercise response desk', -0.008, 0.009, '#b26427'],
          ['Secondary · exercise support desk', 0.013, -0.013, '#446d92'],
        ] as const) {
          const end: L.LatLngTuple = [focus.lat + dy, focus.lon + dx];
          L.polyline([xy(focus), end], { color, weight: 2, dashArray: '5 7' })
            .bindTooltip('Illustrative connection · no travel estimate')
            .addTo(group);
          L.circleMarker(end, { radius: 8, color, fillOpacity: 1 })
            .bindTooltip(title, { permanent: rows.length === 1 })
            .addTo(group);
        }
      }
      for (const r of overlays?.resources || []) {
        const icon = L.divIcon({
          className: 'geo-facility facility-' + (r.kind in officeSymbols ? r.kind : 'other'),
          html: officeSymbols[r.kind] || '+',
          iconSize: [29, 29],
        });
        L.marker(xy(r), { icon, title: r.name, alt: r.name })
          .bindTooltip(label(r.kind + ' · ' + r.name))
          .addTo(group);
      }
      for (const r of overlays?.responders || [])
        if (r.expires > Date.now() / 1000)
          L.circleMarker(xy(r), { color: '#705b9c', radius: 6 })
            .bindTooltip(
              label(
                'Shared position · ' +
                  r.actor +
                  ' · shared ' +
                  new Date((r.expires - 300) * 1000).toLocaleTimeString(),
              ),
            )
            .addTo(group);
      if (roadLine?.length) {
        L.polyline(roadLine, { color: '#7f173f', weight: 4 })
          .bindTooltip('Provider driving route')
          .addTo(group);
        map.fitBounds(L.latLngBounds(roadLine));
      } else
        fit(
          map,
          rows.flatMap((r) => (r.pin ? [r.pin] : [])),
        );
    }
    return () => {
      map.off('zoomend', render);
      density?.();
      group.remove();
    };
  }, [map, rows, selected, geo, overlays, roadLine, token, ownerView]);
  const focus = geo?.focus;
  useEffect(() => {
    if (map && focus) fit(map, focus.points, focus.zoom);
  }, [map, focus]);
  return (
    <div className="v-map-wrap location-card">
      {!geo && (
        <div className="v-map-key">
          <span>
            <i />
            Incident location
          </span>
          <span>
            <i />
            {ownerView ? 'Reported accuracy' : token ? 'Verified resource' : 'Exercise response desks'}
          </span>
          <span>
            <i />
            {ownerView ? 'Private receipt' : token ? 'Shared position' : 'Illustrative perimeter'}
          </span>
        </div>
      )}
      {enabled ? (
        <div className="v-map-stage">
          <div
            ref={host}
            className="v-map-canvas"
            aria-label={geo ? 'Incident and department map' : 'Tactical incident map'}
          />
          {!geo && (
            <div className="v-map-switch">
              <button aria-pressed={!satellite} onClick={() => setSatellite(false)}>
                Street (OSM)
              </button>
              <button
                disabled={!overlays?.satellite || !overlays.attribution}
                aria-pressed={satellite}
                onClick={() => setSatellite(true)}
              >
                Satellite
              </button>
            </div>
          )}
        </div>
      ) : (
        <div className="v-map-consent">
          <Layers size={34} />
          <strong>View the map</strong>
          <button onClick={() => enable(true)}>Load OpenStreetMap</button>
          <small>Loading street tiles shares the map area with OpenStreetMap.</small>
        </div>
      )}
      {unavailable && (
        <p role="status">
          Street tiles unavailable. Pins and lists remain available.{' '}
          <button onClick={() => retry((n) => n + 1)}>Retry tiles</button>
        </p>
      )}
      {!geo && (
        <small>
          <MapPin size={12} /> {rows.filter((r) => !r.pin).length} without a pin ·{' '}
          {token || ownerView ? 'Reported locations' : 'Illustrative locations in Lucknow'} {error}
        </small>
      )}
    </div>
  );
}
