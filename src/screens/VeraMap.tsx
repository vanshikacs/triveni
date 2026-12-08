import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Layers, MapPin } from 'lucide-react';
import { category, type Incident } from '../lib/vera';
import { request } from '../lib/live';
type Overlays = {
  satellite: string | null;
  attribution: string;
  resources: { name: string; kind: string; lat: number; lon: number }[];
  responders: { actor: string; lat: number; lon: number; expires: number }[];
};
export default function VeraMap({
  rows,
  selected,
  onPick,
  token,
}: {
  rows: Incident[];
  selected: string;
  onPick: (id: string) => void;
  token?: string;
}) {
  const host = useRef<HTMLDivElement>(null),
    pick = useRef(onPick);
  pick.current = onPick;
  const [enabled, setEnabled] = useState(!token),
    [satellite, setSatellite] = useState(false),
    [unavailable, setUnavailable] = useState(false);
  const [overlays, setOverlays] = useState<Overlays | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    if (!token) return;
    let active = true;
    const fetchLayers = () =>
      request<Overlays>('/officer/tactical', { Authorization: 'Bearer ' + token })
        .then((v) => {
          if (active) {
            setOverlays(v);
            setError('');
          }
        })
        .catch(() => {
          if (active) {
            setOverlays(null);
            setError('Resource overlays unavailable');
          }
        });
    void fetchLayers();
    const t = setInterval(fetchLayers, 20000);
    return () => {
      active = false;
      clearInterval(t);
    };
  }, [token]);
  const positions = JSON.stringify(
    rows.flatMap((r) =>
      r.pin ? [{ ...r.pin, id: r.incident_id, category: category(r), priority: r.priority }] : [],
    ),
  );
  useEffect(() => {
    if (!enabled || !host.current) return;
    const map = L.map(host.current, {
      scrollWheelZoom: false,
      zoomAnimation: false,
      markerZoomAnimation: false,
      fadeAnimation: false,
      trackResize: false,
    }).setView([26.85, 80.95], 11);
    const pins = JSON.parse(positions) as {
      lat: number;
      lon: number;
      id: string;
      category: string;
      priority: string;
      accuracy_m: number | null;
    }[];
    const tiles = L.tileLayer(
      satellite && overlays?.satellite
        ? overlays.satellite
        : 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      {
        maxZoom: 19,
        attribution: satellite
          ? 'Satellite imagery'
          : '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      },
    ).addTo(map);
    let success = false;
    setUnavailable(false);
    tiles.on('tileload', () => {
      success = true;
      setUnavailable(false);
    });
    tiles.on('tileerror', () => {
      if (!success) setUnavailable(true);
    });
    for (const p of pins) {
      const chosen = p.id === selected;
      const point: L.LatLngTuple = [p.lat, p.lon];
      const label = document.createElement('strong');
      label.textContent = p.category + ' · ' + p.id;
      const icon = L.divIcon({
        className: 'vera-marker ' + (chosen ? 'chosen ' : '') + p.priority,
        html: chosen ? '◎' : '●',
        iconSize: [chosen ? 32 : 22, chosen ? 32 : 22],
      });
      L.marker(point, { icon, title: label.textContent, alt: label.textContent })
        .bindTooltip(label, { permanent: chosen, direction: 'top', offset: [0, -15] })
        .on('click', () => pick.current(p.id))
        .addTo(map);
      if (chosen && p.accuracy_m)
        L.circle(point, { radius: p.accuracy_m, color: '#9a1b44', weight: 1 })
          .bindTooltip('Reported GPS accuracy')
          .addTo(map);
    }
    const focus = pins.find((p) => p.id === selected);
    if (!token && focus) {
      const centre: L.LatLngTuple = [focus.lat, focus.lon];
      L.circle(centre, { radius: 250, color: '#ae3659', weight: 1, dashArray: '4 5', fillOpacity: 0.08 })
        .bindTooltip('Illustrative 250 m exercise perimeter')
        .addTo(map);
      const resources: [string, number, number, string][] = [
        ['Primary · exercise response desk', -0.008, 0.009, '#b26427'],
        ['Secondary · exercise support desk', 0.013, -0.013, '#446d92'],
      ];
      for (const [label, dy, dx, color] of resources) {
        const pos: L.LatLngTuple = [focus.lat + dy, focus.lon + dx];
        L.polyline([centre, pos], { color, weight: 2, dashArray: '5 7', opacity: 0.7 })
          .bindTooltip('Illustrative connection · no travel estimate')
          .addTo(map);
        L.circleMarker(pos, { radius: 8, color, fillOpacity: 1 })
          .bindTooltip(label, { permanent: pins.length === 1, direction: 'top' })
          .addTo(map);
      }
    }
    for (const r of overlays?.resources || []) {
      const n = document.createElement('span');
      n.textContent = r.kind + ' · ' + r.name;
      L.circleMarker([r.lat, r.lon], { color: '#387a7e', radius: 7 }).bindTooltip(n).addTo(map);
    }
    for (const r of overlays?.responders || []) {
      if (r.expires < Date.now() / 1000) continue;
      const n = document.createElement('span');
      n.textContent = 'Shared position · ' + r.actor;
      L.circleMarker([r.lat, r.lon], { color: '#705b9c', radius: 6 }).bindTooltip(n).addTo(map);
    }
    if (pins.length)
      map.fitBounds(L.latLngBounds(pins.map((p) => [p.lat, p.lon])), { padding: [45, 40], maxZoom: 15 });
    let mounted = true;
    const observer = new ResizeObserver(() => {
      if (mounted) map.invalidateSize({ pan: false });
    });
    observer.observe(host.current);
    return () => {
      mounted = false;
      observer.disconnect();
      map.stop();
      map.remove();
    };
  }, [enabled, positions, selected, satellite, overlays, token]);
  return (
    <div className="v-map-wrap location-card">
      <div className="v-map-key">
        <span>
          <i />
          Incident location
        </span>
        <span>
          <i />
          {token ? 'Verified resource' : 'Exercise response desks'}
        </span>
        <span>
          <i />
          {token ? 'Shared position' : 'Illustrative perimeter'}
        </span>
      </div>
      {enabled ? (
        <div className="v-map-stage">
          <div ref={host} className="v-map-canvas" aria-label="Tactical incident map" />
          <div className="v-map-switch">
            <button aria-pressed={!satellite} onClick={() => setSatellite(false)}>
              Street (OSM)
            </button>
            <button
              disabled={!overlays?.satellite || !overlays.attribution}
              title="Requires a configured imagery source"
              aria-pressed={satellite}
              onClick={() => setSatellite(true)}
            >
              Satellite
            </button>
          </div>
        </div>
      ) : (
        <div className="v-map-consent">
          <Layers size={34} />
          <strong>{rows.filter((r) => r.pin).length} reported incident locations</strong>
          <button onClick={() => setEnabled(true)}>Load OpenStreetMap</button>
          <small>Loading street tiles shares the map area with OpenStreetMap.</small>
        </div>
      )}
      <small>
        <MapPin size={12} /> {rows.filter((r) => !r.pin).length} without a pin ·{' '}
        {token ? 'Reported locations' : 'Illustrative locations in Lucknow'}
        {unavailable ? ' · Street tiles unavailable. Pins remain visible.' : ''}
        {error ? ' · ' + error : ''}
        {satellite ? ' · ' + overlays?.attribution : ''}
      </small>
    </div>
  );
}
