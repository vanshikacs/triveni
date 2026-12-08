import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import './vera.css';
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
  onPick,onLocationPick,
  token,
  caseId,
  ownerView=false,
  roadLine,
}: {
  onLocationPick?:(lat:number,lon:number)=>void;
  ownerView?:boolean;
  roadLine?:[number,number][];
  rows: Pick<Incident,'incident_id'|'pin'|'category'|'map_category'|'priority'>[];
  selected: string;
  onPick: (id: string) => void;
  token?: string;
  caseId?:string;
}) {
  const host = useRef<HTMLDivElement>(null),
    pick = useRef(onPick);
  const place=useRef(onLocationPick);
  useEffect(()=>{pick.current=onPick;place.current=onLocationPick;},[onPick,onLocationPick]);
  const [enabled, setEnabled] = useState(!token&&!ownerView),
    [satellite, setSatellite] = useState(false),
    [unavailable, setUnavailable] = useState(false);
  const [overlays, setOverlays] = useState<Overlays | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    if (!token) return;
    let active = true;
    const fetchLayers = () =>
      request<Overlays>(caseId?'/officer/cases/'+caseId+'/response':'/officer/tactical', { Authorization: 'Bearer ' + token })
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
  }, [token,caseId]);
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
    map.on('click',e=>place.current?.(e.latlng.lat,e.latlng.lng));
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
    const layer=L.layerGroup().addTo(map);
    const symbols:Record<string,string>={accident:'↯','medical emergency':'+',health:'+',fire:'♨',road:'≋',water:'≈',power:'ϟ',sanitation:'♲',streetlight:'☼',other:'●'};
    function renderPins(){
      layer.clearLayers();
      const groups=new Map<string,typeof pins>();
      for(const pin of pins){
        const xy=map.project([pin.lat,pin.lon],map.getZoom());
        const key=map.getZoom()>=18?pin.id:Math.floor(xy.x/40)+','+Math.floor(xy.y/40);
        const group=groups.get(key)||[];group.push(pin);groups.set(key,group);
      }
      for(const group of groups.values()){
        const p=group[0];
        if(group.length>1){
          const points=group.map(v=>L.latLng(v.lat,v.lon));
          const bounds=L.latLngBounds(points);
          L.marker(bounds.getCenter(),{title:group.length+' incidents · zoom in',icon:L.divIcon({className:'vera-marker chosen',html:String(group.length),iconSize:[32,32]})})
            .on('click',()=>map.setView(bounds.getCenter(),Math.min(18,map.getZoom()+2))).addTo(layer);
          continue;
        }
      const chosen = p.id === selected;
      const point: L.LatLngTuple = [p.lat, p.lon];
      const label = document.createElement('strong');
      label.textContent = p.category + ' · ' + p.id;
      const icon = L.divIcon({
        className: 'vera-marker ' + (chosen ? 'chosen ' : '') + p.priority,
        html: symbols[p.category.toLowerCase()] || '●',
        iconSize: [chosen ? 32 : 22, chosen ? 32 : 22],
      });
      L.marker(point, { icon, title: label.textContent, alt: label.textContent })
        .bindTooltip(label, { permanent: chosen, direction: 'top', offset: [0, -15] })
        .on('click', () => pick.current(p.id))
        .addTo(layer);
      if (chosen && p.accuracy_m)
        L.circle(point, { radius: p.accuracy_m, color: '#9a1b44', weight: 1 })
          .bindTooltip('Reported GPS accuracy')
          .addTo(layer);
      }
    }
    renderPins();map.on('zoomend',renderPins);
    const focus = pins.find((p) => p.id === selected);
    if (!token && !ownerView && focus) {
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
      n.textContent = 'Shared position · ' + r.actor+' · shared '+new Date((r.expires-300)*1000).toLocaleTimeString();
      L.circleMarker([r.lat, r.lon], { color: '#705b9c', radius: 6 }).bindTooltip(n).addTo(map);
    }
    if (pins.length)
      map.fitBounds(L.latLngBounds(pins.map((p) => [p.lat, p.lon])), { padding: [45, 40], maxZoom: 15 });
    if(roadLine?.length){L.polyline(roadLine,{color:'#7f173f',weight:4}).bindTooltip('Provider driving route').addTo(map);map.fitBounds(L.latLngBounds(roadLine),{padding:[30,30]});}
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
  }, [enabled, positions, selected, satellite, overlays, token, ownerView,roadLine]);
  return (
    <div className="v-map-wrap location-card">
      <div className="v-map-key">
        <span>
          <i />
          Incident location
        </span>
        <span>
          <i />
          {ownerView?'Reported accuracy':token ? 'Verified resource' : 'Exercise response desks'}
        </span>
        <span>
          <i />
          {ownerView?'Private receipt':token ? 'Shared position' : 'Illustrative perimeter'}
        </span>
      </div>
      {enabled ? (
        <div className="v-map-stage">
          <div ref={host} className="v-map-canvas" aria-label="Tactical incident map" />
          <div className="v-map-switch">
            <button type="button" aria-pressed={!satellite} onClick={() => setSatellite(false)}>
              Street (OSM)
            </button>
            <button type="button"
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
          <button type="button" onClick={() => setEnabled(true)}>Load OpenStreetMap</button>
          <small>Loading street tiles shares the map area with OpenStreetMap.</small>
        </div>
      )}
      <small>
        <MapPin size={12} /> {rows.filter((r) => !r.pin).length} without a pin ·{' '}
        {token||ownerView ? 'Reported locations' : 'Illustrative locations in Lucknow'}
        {unavailable ? ' · Street tiles unavailable. Pins remain visible.' : ''}
        {error ? ' · ' + error : ''}
        {satellite ? ' · ' + overlays?.attribution : ''}
      </small>
    </div>
  );
}
