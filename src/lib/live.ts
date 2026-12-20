import { workspaceSession, mountPath, rememberedDeviceKey } from './workspace';
import { useEffect, useRef, useState } from 'react';

export interface Decision {
  category: string; urgency: string; suggested_department: string | null; summary?: string; clarification_question?:string | null;
  reported_position?:{lat:number;lon:number;accuracy_m:number|null}|null;
  observations?:string[];
  emergency_indicators?: string[]; missing_information?: string[]; uncertainty?: string[]; evidence?: string[];
}
export interface LiveCase {
  id: string; received:number; stage: string; revision: number; safety: string[]; incident_id: string; location_id: string | null;
  current: Decision | null; original?: Decision | null; text?: string; location_label?: string;
  emergency_desks?: string[]; candidates?: {incident_id: string; shared_features: string[]; evidence_ref: string}[];
  run_info: {fallback: string | null; latency_ms: number; estimated_cost_usd: number | null; model_version: string | null;suggested_title?:string;next_action?:string;photo_state?:string} | null;
}
export const api = mountPath ? mountPath+'/api' : (import.meta.env.VITE_TRIVENI_API || '/api').replace(/\/$/, '');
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
    if(!response.ok){
      if(response.status===403&&path.startsWith('/live/staff'))window.dispatchEvent(new Event('triveni-staff-expired'));
      const citizenSession=workspaceSession.getItem('triveni-citizen-session');
      if(response.status===403 && citizenSession && headers.Authorization==='Bearer '+citizenSession &&
          data.detail==='Sign in again to manage your profile.'){
        localStorage.removeItem(rememberedDeviceKey);
        workspaceSession.removeItem('triveni-citizen-session');
        workspaceSession.setItem('triveni-account-expired','1');
        restoreWallet([]);
        window.dispatchEvent(new Event('triveni-account'));
      }
      throw new Error(typeof data.detail==='string'?data.detail:'The service could not accept this request.');
    }
    if(body!==undefined&&/\/(action|decision|message|feedback|interpret|communications)$/.test(path))
      window.dispatchEvent(new Event('triveni-record-updated'));
    return data;
  } catch(error){
    if(abort.signal.aborted||error instanceof TypeError)throw new Error(navigator.onLine?'The service could not be reached. Please retry.':'You are offline. Reconnect to retry.');
    throw error;
  } finally {window.clearTimeout(timeout);signal?.removeEventListener("abort",cancel);}
}

export type Ticket = { request_id: string; token: string; account?: boolean };
export const citizenToken=()=>workspaceSession.getItem('triveni-citizen-session')||'';
export async function resumeCitizen(){
  const device=localStorage.getItem(rememberedDeviceKey);
  if(!device||!navigator.onLine)return;
  try{
    const result=await request<{token:string;alias:string;receipts:Ticket[]}>('/citizen/resume',{}, {});
    if(localStorage.getItem(rememberedDeviceKey)!==device)return;
    workspaceSession.setItem('triveni-citizen-session',result.token);
    workspaceSession.setItem('triveni-citizen-alias',result.alias);
    workspaceSession.removeItem('triveni-account-expired');
    restoreWallet(result.receipts);
    window.dispatchEvent(new Event('triveni-account'));
  }catch(error){
    if(localStorage.getItem(rememberedDeviceKey)!==device)return;
    if(error instanceof Error && error.message==='Sign in again to manage your profile.'){
      localStorage.removeItem(rememberedDeviceKey);
      workspaceSession.removeItem('triveni-citizen-session');
      workspaceSession.setItem('triveni-account-expired','1');
      restoreWallet([]);
      window.dispatchEvent(new Event('triveni-account'));
    }
  }
}
export function useRecordRefresh(refresh:React.Dispatch<React.SetStateAction<number>>){
  useEffect(()=>{const change=()=>refresh(n=>n+1);window.addEventListener('triveni-record-updated',change);
    return()=>window.removeEventListener('triveni-record-updated',change);},[refresh]);
}

export function useLiveUpdates(staffToken?:string){
  const [account,setAccount]=useState(citizenToken);
  useEffect(()=>{const changed=()=>setAccount(citizenToken());window.addEventListener('triveni-account',changed);
    return()=>window.removeEventListener('triveni-account',changed);},[]);
  useEffect(()=>{
    const token=staffToken||account;if(!token)return;
    let cursor='',timer=0;
    const abort=new AbortController();
    const refresh=()=>window.dispatchEvent(new Event('triveni-record-updated'));
    const poll=async()=>{
      let delay=100;
      try{
        const result=await request<{cursor:string}>('/live/'+(staffToken?'staff':'citizen')+'?after='+cursor,{Authorization:'Bearer '+token},undefined,abort.signal);
        if(!abort.signal.aborted&&cursor!==result.cursor){cursor=result.cursor;refresh();}
      }catch{delay=8000;if(!abort.signal.aborted)refresh();}
      if(!abort.signal.aborted)timer=window.setTimeout(poll,delay);
    };
    void poll();window.addEventListener('online',refresh);window.addEventListener('focus',refresh);
    return()=>{abort.abort();clearTimeout(timer);window.removeEventListener('online',refresh);window.removeEventListener('focus',refresh);};
  },[staffToken,account]);
}

function uploadCase(body:unknown,headers:Record<string,string>,progress:(n:number)=>void):Promise<LiveCase>{
  return new Promise((resolve,reject)=>{
    const xhr=new XMLHttpRequest();
    xhr.open('POST',api+'/cases/with-media');xhr.timeout=90000;
    xhr.setRequestHeader('Content-Type','application/json');Object.entries(headers).forEach(([key,v])=>xhr.setRequestHeader(key,v));
    xhr.upload.onprogress=e=>{if(e.lengthComputable)progress(Math.round(100*e.loaded/e.total));};
    xhr.onerror=xhr.ontimeout=()=>reject(new Error('Upload interrupted. Reconnect and retry this receipt.'));
    xhr.onload=()=>{
      try{
        const result=JSON.parse(xhr.responseText);
        if(xhr.status<200||xhr.status>=300)throw new Error(typeof result.detail==='string'?result.detail:'Photo upload was declined.');
        resolve(result);
      }catch(e){reject(e);}
    };
    xhr.send(JSON.stringify(body));
  });
}
type IntakeSubmission = {
  text:string; location:string; location_id:string|null; emergency:boolean; answers:{key:string;value:string}[];
  preferred_language:string; share_local_issue?:boolean; source:{method:string; location_source:string; original_transcript:string|null};
};
export type IntakeMedia = {photo?:string;recording?:{mime:string;content:string}};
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
export function restoreWallet(recovered: Ticket[]) {
  const originals = receipts().filter(t => !t.account);
  const saved = new Set(originals.map(t => t.request_id));
  const next=JSON.stringify([
    ...originals, ...recovered.filter(t=>!saved.has(t.request_id)).map(t=>({...t,account:true})),
  ]);
  if(workspaceSession.getItem(archiveKey)!==next){
    workspaceSession.setItem(archiveKey,next);
    window.dispatchEvent(new Event('triveni-wallet-updated'));
  }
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
  const [progress,setProgress]=useState<number|null>(null);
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
  return {record, busy, error, ticket,progress,
    submit: (body:IntakeSubmission, previewTicket?:Ticket, media?:()=>Promise<IntakeMedia>) => run(async () => {
      if(localStorage.getItem(rememberedDeviceKey)&&!citizenToken()){
        await resumeCitizen();
        if(!citizenToken())throw new Error('Reconnect to restore your account before sending this report.');
      }
      if(workspaceSession.getItem('triveni-account-expired'))throw new Error('Your session expired. Open My Profile to sign in or continue as a guest, then retry.');
      const attachments=media ? await media() : {};
      const t = ticket ?? previewTicket ?? {request_id:crypto.randomUUID(), token:crypto.randomUUID()+crypto.randomUUID()};
      workspaceSession.setItem(ticketKey,JSON.stringify(t)); setTicket(t);
      const session = workspaceSession.getItem('triveni-citizen-session');
      const headers:Record<string,string> = headersFor(t);
      if (session) headers.Authorization = 'Bearer '+session;
      const payload={...body,...attachments,request_id:t.request_id};
      if(media)setProgress(0);
      let r:LiveCase;
      try{r=media?await uploadCase(payload,headers,setProgress):await request<LiveCase>('/cases',headers,payload);}
      finally{setProgress(null);}
      remember(t);
      window.dispatchEvent(new Event('triveni-record-updated'));
      if(active.current) setRecord(r);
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
