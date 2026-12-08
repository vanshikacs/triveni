import type { Pin } from './vera';

export type MapLayer = 'Incidents' | 'Heatmap' | 'Departments';
export type Position = { lat: number; lon: number };
export type Office = Position & {
  name: string;
  kind: string;
  location_id: string;
  district: string | null;
  locality: string;
  demonstration: boolean;
  address?: string;
  area_served?: string;
  services: string[];
  source: string;
  verified_until: number;
  contact_source?: string;
  verified_phone?: string;
  verified_email?: string;
  department_id?: string;
  role?: 'primary' | 'supporting';
  distance_m?: number;
};
export type MapPoint = {
  incident_id: string;
  case_id: string | null;
  case_ids?: string[];
  receipt?: string;
  pin: Pin | null;
  category: string;
  map_category?: string;
  status?: string;
  area: string | null;
  district: string | null;
  priority: string;
  department?: string | null;
  supporting?: string[];
  offices?: Office[];
  location?: string;
  received?: number;
  latest?: { kind: string; at: number; note?: string } | null;
  incident_count: number;
  complaint_count: number;
  active_count: number;
  severity_counts: Record<string, number>;
  category_counts: Record<string, number>;
  density?: string;
};
export type Snapshot = {
  points: MapPoint[];
  unlocated: MapPoint[];
  hotspots: MapPoint[];
  resources: Office[];
  districts: string[];
  as_of: number;
};
export type HeatMode = 'incidents' | 'complaints' | 'severity';
export const defaultHeat = { intensity: 100, radius: 48, opacity: 82, threshold: 4 };
export const levels: Record<string, string> = {
  P1: 'Critical',
  P2: 'High',
  P3: 'Medium',
  P4: 'Low',
  unknown: 'Unassessed',
};
export const severityWeights: Record<string, number> = { P1: 8, P2: 4, P3: 2, P4: 1, unknown: 1 };
export const officeKey = (o: Office) => [o.location_id, o.kind, o.name, o.lat, o.lon].join('|');
export function metres(value: number) {
  return value < 1000 ? Math.round(value) + ' m' : (value / 1000).toFixed(1) + ' km';
}
export function breakdown(counts: Record<string, number>) {
  return Object.entries(counts)
    .sort()
    .map(([level, n]) => n + ' ' + (levels[level] || level))
    .join(' · ');
}
export type Focus = { key: number; points: Position[]; zoom?: number };
export type GeoOverlay = {
  layer: MapLayer;
  mode: HeatMode;
  heat: typeof defaultHeat;
  resources: Office[];
  chosenOffice: string;
  focus: Focus | null;
  origin: Position | null;
  onOffice: (key: string) => void;
  onCluster: (ids: string[], counts: Record<string, number>) => void;
};
