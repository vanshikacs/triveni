import { useEffect, useState } from 'react';
import { headersFor, pathFor, receipts, request, restoreWallet, type Ticket } from './live';
import {workspaceSession} from './workspace';
import { type Detail, errorText } from './workflow';
import { type Incident, type Pin } from './vera';

export type Conversation = {
  id: string;
  incident: string;
  title: string;
  department: string | null;
  status: string;
  location: string;
  pin: Pin | null;
  priority: string;
  headers: Record<string, string>;
  supporting?: boolean;
  received?:number;
  workStatus?:string;
  update?:string;
};
export function receiptEntry(d: Detail, headers: Record<string, string>): Conversation {
  const c = d.case,
    p = c.current,
    match = d.location?.match(/GPS\s+(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)/);
  return {
    id: c.id,
    received:c.received,workStatus:d.work.status,update:d.timeline.at(-1)?.note || undefined,
    incident: c.incident_id,
    title: p?.summary || p?.category || 'Awaiting assessment',
    department: p?.suggested_department || null,
    status: d.case_status,
    location: d.location || c.location_id || '',
    pin: p?.reported_position || (match ? { lat: +match[1], lon: +match[2], accuracy_m: null } : null),
    priority: p?.urgency || '',
    headers,
  };
}
export function useCaseDirectory(token?: string, enabled = true) {
  const [rows, setRows] = useState<Conversation[]>([]),
    [busy, setBusy] = useState(enabled),
    [error, setError] = useState(''),
    [version, bump] = useState(0);
  useEffect(() => {
    if (!enabled) return;
    const change = () => bump((n) => n + 1);
    const refresh = () => { if (document.visibilityState === 'visible') change(); };
    window.addEventListener('triveni-account', change);
    window.addEventListener('triveni-record-updated', change);
    window.addEventListener('focus', refresh);
    const timer = window.setInterval(refresh, 30000);
    return () => {
      window.removeEventListener('triveni-account', change);
      window.removeEventListener('triveni-record-updated', change);
      window.removeEventListener('focus', refresh);
      window.clearInterval(timer);
    };
  }, [enabled]);
  useEffect(() => {
    if (!enabled) {
      setBusy(false);
      setRows([]);
      return;
    }
    let active = true;
    setBusy(true);
    setError('');
    async function load() {
      const items: Conversation[] = [];
      const failures: string[] = [];
      if (token) {
        const headers = { Authorization: 'Bearer ' + token };
        const result = await request<{ incidents: Incident[] }>('/officer/command-center', headers);
        for (const r of result.incidents)
          for (const id of r.cases)
            items.push({
              id, received:r.received,
              incident: r.incident_id,
              title: r.summary || r.category || 'Awaiting review',
              department: r.department,
              status: r.status,
              location: r.address || r.area || '',
              pin: r.pin,
              priority: r.priority,
              headers,
            });
        const invitations = await request<
          { case_id: string; department: string; can_respond: boolean; state: string }[]
        >('/officer/assistance', headers);
        for (const r of invitations)
          if (r.can_respond && r.state === 'acknowledged' && !items.some((i) => i.id === r.case_id))
            items.push({
              id: r.case_id,
              incident: '',
              title: 'Supporting consultation',
              department: r.department,
              status: r.state,
              location: '',
              priority: '',
              pin: null,
              headers,
              supporting: true,
            });
      } else {
        const session = workspaceSession.getItem('triveni-citizen-session');
        if (session) {
          const wallet = await request<{receipts:Ticket[]}>('/citizen/receipts',{Authorization:'Bearer '+session},{});
          if (!active || workspaceSession.getItem('triveni-citizen-session') !== session) return;
          restoreWallet(wallet.receipts);
        }
        for (const t of receipts()) {
          if (!active) return;
          const headers = headersFor(t);
          try {
            const d = await request<Detail>(pathFor(t) + '/timeline', headers);
            items.push(receiptEntry(d, headers));
            for (const c of d.children || []) {
              try {
                items.push(
                  receiptEntry(await request<Detail>('/cases/' + c.id + '/timeline', headers), headers),
                );
              } catch (e) {
                failures.push(c.id + ': ' + errorText(e));
              }
            }
          } catch (e) {
            failures.push(pathFor(t).slice(7) + ': ' + errorText(e));
          }
        }
      }
      if (active) {
        setRows(items);
        setError(failures.join(' · '));
      }
    }
    void load()
      .catch((e) => {
        if (active) {
          setRows([]);
          setError(errorText(e));
        }
      })
      .finally(() => {
        if (active) setBusy(false);
      });
    return () => {
      active = false;
    };
  }, [token, version, enabled]);
  return { rows, busy, error, retry: () => bump((v) => v + 1) };
}
