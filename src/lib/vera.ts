import { workspaceSession } from './workspace';
import directory from '../../data/department_directory.json';
import type { Detail, Work } from './workflow';

export const sections = [
  ['overview', 'Command Center'],
  ['priority', 'Incidents'],
  ['orchestrator', 'Response Orchestrator'],
  ['updates', 'Live Communications'],
  ['map', 'Map View'],
  ['rooms', 'Video Rooms'],
  ['authorities', 'Departments'],
  ['reports', 'Reports and Audit'],
  ['analytics', 'Analytics'],
] as const;
export type Section = (typeof sections)[number][0];
export const isSection = (key: string): key is Section => sections.some(([id]) => id === key);
export const departmentName = (id: string | null) =>
  directory.departments.find((d) => d.id === id)?.name || 'Human routing review';
export type Pin = { lat: number; lon: number; accuracy_m: number | null };
export type Incident = Work & {
  received: number;
  review_due: number | null;
  overdue: boolean;
  priority: string;
  category: string | null;
  department: string | null;
  area: string | null;
  address: string | null;
  district: string | null;
  cases: string[];
  summary: string;
  pin: Pin | null;
  uncertain: boolean;
  room_open: boolean;
  members: number;
  sampleScore?: number;
  acknowledged_at?: number|null;
  acknowledgement_minutes?:number|null;
  age_minutes?:number;
  review_remaining_minutes?:number|null;
  map_category?:string;
  priority_score?: number;
  ranking_reasons?: string[];
  completed_at?: number | null;
};
export type Facts = Detail & {
  parent_id?: string | null;
  observations: { people_affected_evidence: string[]; injury_observations: string[] };
  audit: { seq: number; at: number; actor: string; action: string }[];
};
export const bands: Record<string, string> = { P1: 'Critical', P2: 'High', P3: 'Medium', P4: 'Low' };
export const category = (r: Pick<Incident,'category'|'map_category'>) => (r.map_category || r.category || 'Unclassified').replaceAll('_', ' ');
export const band = (r: Incident) => bands[r.priority] || 'Awaiting review';
export const titleCase = (s: string) => s.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());
export const resolved = (r: Incident) => r.status === 'verified';
export function age(at: number) {
  const minutes = Math.max(0, Math.floor((Date.now() / 1000 - at) / 60));
  return minutes < 1
    ? 'Just now'
    : minutes < 60
      ? minutes + 'm ago'
      : minutes < 1440
        ? Math.floor(minutes / 60) + 'h ago'
        : Math.floor(minutes / 1440) + 'd ago';
}
export function rank(r: Incident) {
  // Ordering within each safety band. The oldest overdue review rises first.
  const due = r.review_due,
    now = Date.now() / 1000;
  return [
    r.priority === 'unknown' ? 'P2' : r.priority,
    resolved(r) ? 1 : 0,
    !r.first_review && due && due < now ? 0 : 1,
    -(r.priority_score || r.sampleScore || 0),
    due ?? Infinity,
    r.received,
  ] as const;
}
export function compare(a: Incident, b: Incident) {
  const x = rank(a),
    y = rank(b);
  for (let i = 0; i < x.length; i++) {
    if (x[i] < y[i]) return -1;
    if (x[i] > y[i]) return 1;
  }
  return 0;
}
export function counts(rows: Incident[], field: (r: Incident) => string) {
  const c = new Map<string, number>();
  for (const r of rows) {
    const k = field(r);
    c.set(k, (c.get(k) || 0) + 1);
  }
  return [...c.entries()].sort((a, b) => b[1] - a[1]);
}
export type DemoEvent = { at: number; kind: string; note: string; actor: string };
export type DemoChanges = Record<string, DemoEvent[]>;
export function readChanges(): DemoChanges {
  try {
    return JSON.parse(workspaceSession.getItem('triveni-vera-exercise') || '{}');
  } catch {
    return {};
  }
}
type Example = [string, string, string, string, string, string, number, number, number, string, number];
const examples: Example[] = [
  [
    '1111',
    'Fire',
    'Smoke and flames are spreading through a shop at Hazratganj Market. Two people are reported on the upper floor.',
    'Hazratganj Market, Lucknow',
    'TRV-fire',
    'P1',
    95,
    26.8524,
    80.9431,
    'in_progress',
    2,
  ],
  [
    '2222',
    'Accident',
    'A bus and a car collided near the flyover. A passenger is unconscious and the road is blocked.',
    'Shaheed Path flyover, Gomti Nagar, Lucknow',
    'TRV-police',
    'P1',
    94,
    26.8529,
    81.024,
    'assigned',
    2,
  ],
  [
    '2223',
    'Accident',
    'A car overturned at the crossing. An eyewitness reports a possible injury.',
    'Gomti Nagar crossing, Lucknow',
    'TRV-police',
    'P1',
    90,
    26.863,
    81.004,
    'in_progress',
    0,
  ],
  [
    '5555',
    'Medical emergency',
    'A passenger collapsed in the station waiting area. A witness reports that they are unresponsive.',
    'Platform 1, Charbagh Railway Station, Lucknow',
    'TRV-health',
    'P1',
    88,
    26.831,
    80.919,
    'assigned',
    3,
  ],
  [
    '3333',
    'Water leakage',
    'A leaking water main is flooding the road near the metro entrance.',
    'University Road, Lucknow',
    'TRV-water-urban',
    'P3',
    48,
    26.866,
    80.936,
    'accepted',
    0,
  ],
  [
    '4444',
    'Streetlight problems',
    'The streetlights have been out for four nights along the residential lane.',
    'Sector B, Aliganj, Lucknow',
    'TRV-lighting',
    'P4',
    22,
    26.899,
    80.941,
    'new',
    0,
  ],
];
export function demoRows(changes: DemoChanges): Incident[] {
  const key = 'triveni-vera-exercise-start';
  const base = Number(workspaceSession.getItem(key)) || Math.floor(Date.now() / 1000);
  workspaceSession.setItem(key, String(base));
  return examples.map(
    ([id, cat, summary, address, department, priority, score, lat, lon, status, members], i) => {
      const received = base - [68, 81, 92, 61, 132, 300][i] * 60;
      const incident_id = 'VR-' + id;
      return {
        incident_id,
        cases: ['DEMO-' + id],
        received,
        review_due: received + 86400,
        overdue: false,
        priority,
        category: cat,
        summary,
        address,
        area: 'Lucknow',
        district: 'Lucknow',
        department,
        status,
        assignee: members ? 'Exercise desk' : null,
        first_review: members ? received + 228 : null,
        cycle: 0,
        revision: 0,
        pin: { lat, lon, accuracy_m: 8 + i },
        uncertain: i === 2,
        members,
        room_open: members > 0 || !!changes[incident_id]?.some((e) => e.kind === 'room_opened'),
        sampleScore: score,
      };
    },
  );
}
export function demoFacts(r: Incident, changes: DemoChanges): Facts {
  const decision = {
    category: category(r),
    urgency: r.priority,
    suggested_department: r.department,
    summary: r.summary,
    evidence: [r.summary],
    missing_information: r.uncertain ? ['Verify injury with the reporter'] : [],
  };
  const events: DemoEvent[] = [
    { at: r.received, kind: 'complaint_received', note: r.summary, actor: 'citizen' },
    {
      at: r.received + 1,
      kind: 'assessment_recorded',
      note: 'Exercise priority · ' + band(r),
      actor: 'system',
    },
    { at: r.received + 3, kind: 'department_routed', note: departmentName(r.department), actor: 'system' },
    ...(changes[r.incident_id] || []),
  ];
  return {
    case: {
      id: r.cases[0],
      received: r.received,
      stage: 'exercise',
      revision: 0,
      safety: r.priority === 'P1' ? [category(r)] : [],
      incident_id: r.incident_id,
      location_id: null,
      current: decision,
      run_info: null,
    },
    work: r,
    case_status: r.status,
    original_text: r.summary,
    location: r.address || '',
    evidence: [],
    feedback: [],
    recognition: null,
    timeline: events.map((e, i) => ({
      ...e,
      id: i + 1,
      original_language: 'en',
      translation: null,
      translation_language: null,
    })),
    observations: {
      people_affected_evidence: /two people/i.test(r.summary) ? [r.summary] : [],
      injury_observations: /injury|unconscious|unresponsive/i.test(r.summary) ? [r.summary] : [],
    },
    audit: [],
  };
}
export function exportCsv(rows: Record<string, unknown>[]) {
  if (!rows.length) return;
  const safe = (v: unknown) => {
    let s = String(v ?? '');
    if (/^[\s]*[=+@-]/.test(s)) s = "'" + s;
    return '"' + s.replaceAll('"', '""') + '"';
  };
  const cols = Object.keys(rows[0]);
  const csv = [cols, ...rows.map((r) => cols.map((c) => r[c]))]
    .map((line) => line.map(safe).join(','))
    .join('\r\n');
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'triveni-incident-register.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
