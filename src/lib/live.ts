import { workspaceSession, hostedJury } from './workspace';
import { useEffect, useRef, useState } from 'react';

export interface Decision {
  category: string; urgency: string; suggested_department: string | null; summary?: string; clarification_question?:string | null;
  reported_position?:{lat:number;lon:number;accuracy_m:number|null}|null;
  emergency_indicators?: string[]; missing_information?: string[]; uncertainty?: string[]; evidence?: string[];
}
export interface LiveCase {
  id: string; received:number; stage: string; revision: number; safety: string[]; incident_id: string; location_id: string | null;
  current: Decision | null; original?: Decision | null; text?: string; location_label?: string;
  emergency_desks?: string[]; candidates?: {incident_id: string; shared_features: string[]; evidence_ref: string}[];
  run_info: {fallback: string | null; latency_ms: number; estimated_cost_usd: number | null; model_version: string | null} | null;
}
export const api = hostedJury ? '/jury-workspace/api' : (import.meta.env.VITE_TRIVENI_API || '/api').replace(/\/$/, '');
export async function request<T>(path: string, headers: Record<string,string>, body?: unknown,signal?:AbortSignal): Promise<T> {
  const abort=new AbortController(),timeout=window.setTimeout(()=>abort.abort(),30000);
  const cancel=()=>abort.abort();signal?.addEventListener("abort",cancel,{once:true});if(signal?.aborted)cancel();
  try {
    const response=await fetch(api+path,{
      method:body===undefined?'GET':'POST',headers:{...headers,...(body===undefined?{}:{'Content-Type':'application/json'})},
      body:body===undefined?undefined:JSON.stringify(body),signal:abort.signal,cache:'no-store'
    });
    if(!response.headers.get('content-type')?.includes('application/json'))throw new Error('Service unavailable. Retry after reconnecting.');
    const data=await response.json();
    if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:'The service could not accept this request.');
    if(body!==undefined&&(path==='/cases'||/\/(action|decision|message|feedback|interpret)$/.test(path)))
      window.dispatchEvent(new Event('triveni-record-updated'));
    return data;
  } catch(error){
    if(abort.signal.aborted||error instanceof TypeError)throw new Error(navigator.onLine?'The service could not be reached. Please retry.':'You are offline. Reconnect to retry.');
    throw error;
  } finally {window.clearTimeout(timeout);signal?.removeEventListener("abort",cancel);}
}

export type Ticket = { request_id: string; token: string };
const ticketKey = 'triveni-current-receipt-v2';
export const pathFor = (t: Ticket) => '/cases/TC-' + t.request_id.replaceAll('-', '');
export const headersFor = (t: Ticket) => ({'X-Case-Token': t.token});
const archiveKey = 'triveni-case-wallet-v1';
export function receipts(): Ticket[] {
  try { return JSON.parse(workspaceSession.getItem(archiveKey) || '[]'); } catch { return []; }
}
export function remember(t: Ticket) {
  workspaceSession.setItem(archiveKey,JSON.stringify([t,...receipts().filter(x=>x.request_id!==t.request_id)]));
}
export function startNewIntake(){
  try {
    const latest:Ticket|null=JSON.parse(workspaceSession.getItem(ticketKey)||'null');
    if(latest&&receipts().some(r=>r.request_id===latest.request_id))workspaceSession.removeItem(ticketKey);
  } catch { /* An unconfirmed receipt stays available for recovery. */ }
}
const describe = (err: unknown) => err instanceof Error ? err.message : 'The service could not be reached.';

export function useReceipt(enabled: boolean) {
  const [ticket,setTicket] = useState<Ticket | null>(() => {
    try { return JSON.parse(workspaceSession.getItem(ticketKey) || 'null'); } catch { return null; }
  });
  const [record,setRecord] = useState<LiveCase | null>(null);
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const lock = useRef(false);
  const active = useRef(true);
  useEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);
  useEffect(() => {
    let valid = true;
    if (enabled && ticket && !lock.current) request<LiveCase>(pathFor(ticket),headersFor(ticket))
      .then(r => { if(valid) { remember(ticket); setRecord(r); } }).catch(e => { if(valid) setError(describe(e)); });
    return () => { valid = false; };
  }, [enabled,ticket]);

  async function run(action: () => Promise<void>) {
    if (lock.current) return;
    lock.current=true; setBusy(true); setError('');
    try { await action(); } catch(e) { if(active.current) setError(describe(e)); }
    finally { lock.current=false; if(active.current) setBusy(false); }
  }
  async function process(t: Ticket) {
    const r = await request<LiveCase>(pathFor(t)+'/process',headersFor(t),{});
    if(active.current) setRecord(r);
  }
  return {record, busy, error, ticket,
    submit: (text: string, location: string, location_id: string | null, attach?: (t:Ticket)=>Promise<void>, emergency=false,previewTicket?:Ticket,answers?:{key:string;value:string}[],preferred_language?:string) => run(async () => {
      const t = ticket ?? previewTicket ?? {request_id:crypto.randomUUID(), token:crypto.randomUUID()+crypto.randomUUID()};
      workspaceSession.setItem(ticketKey,JSON.stringify(t)); setTicket(t);
      const r = await request<LiveCase>('/cases',headersFor(t),{request_id:t.request_id,text,location,location_id,emergency,answers,preferred_language});
      remember(t);
      if(active.current) setRecord(r);
      if(attach) await attach(t);
      let next=r;
      for (let i=0; active.current && ['received','processing'].includes(next.stage) && i<45; i++) {
        await new Promise(resolve=>setTimeout(resolve,550));
        if(!active.current) break;
        next=await request<LiveCase>(pathFor(t),headersFor(t));
        if(active.current) setRecord(next);
      }
    }),
    retry: () => run(async () => { if(ticket) await process(ticket); }),
    refresh: () => run(async () => { if(ticket) setRecord(await request<LiveCase>(pathFor(ticket),headersFor(ticket))); }),
    clear: () => { workspaceSession.removeItem(ticketKey); setTicket(null); setRecord(null); setError(''); },
  };
}
