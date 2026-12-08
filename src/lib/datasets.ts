import type lgd from '../../data/lgd_up.json';
import type directory from '../../data/department_directory.json';

export const languages = { hi: 'Hindi', hinglish: 'Hinglish', en: 'English', awa: 'Awadhi', bho: 'Bhojpuri' };

export interface Fixture {
  id: string;
  language: keyof typeof languages;
  text: string;
  location_id: string | null;
  reported_at: string;
  expected: {
    category: string;
    urgency: string;
    department_ids: string[];
    emergency_indicators: string[];
    disposition: string;
    clarification: string | null;
    incident_id: string | null;
    distinct_from: string[];
  };
  scenario_events: { type: string; actor: string; [field: string]: string | number }[];
}

export interface Catalog {
  lgd: typeof lgd;
  directory: typeof directory;
  reports: Fixture[];
}

export async function loadCatalog(signal: AbortSignal): Promise<Catalog> {
  const api = import.meta.env.VITE_TRIVENI_API?.replace(/\/$/, '');
  if (api) {
    const response = await fetch(`${api}/datasets/demo`, { signal });
    if (!response.ok) throw new Error('The demo database is unavailable.');
    return response.json();
  }
  const [lgd, directory, reports] = await Promise.all([
    import('../../data/lgd_up.json'),
    import('../../data/department_directory.json'),
    import('../../data/grievances.jsonl?raw'),
  ]);
  return { lgd: lgd.default, directory: directory.default, reports: reports.default.trim().split('\n').map(row => JSON.parse(row)) };
}
