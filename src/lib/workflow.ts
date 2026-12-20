import { useEffect, useState } from 'react';
import { request, type LiveCase } from './live';

export type Work = {incident_id:string; status:string; assignee:string|null; revision:number; cycle:number; first_review:number|null};
type Evidence = {id:string; actor:string; caption:string; photo:number; cycle:number|null};
export type Verification={id:number;state:string;reason:string;actor:string;at:number};
export type Detail = {required_work?:{department:string;due:number|null;state:string}[];intake_answers?:{key:string;value:string}[];case:LiveCase; case_status:string; original_text:string; location:string; work:Work; evidence:Evidence[];
  reporter_reference?:string|null;
  intake_source?:{channel:string;method:string;location_source:string;preferred_language:string|null;original_transcript:string|null;audio_event:number|null}|null;
  credits?:{kind:string;points:number;at:number}[];
  credibility?:{verification:string;reported_people:number|null;coverage:Record<string,boolean>;independent_receipts:number;similar_candidates:number;safety_reasons:string[];observations:{injury_observations:string[]}};
  children?:{id:string;category:string;department:string|null;status:string;priority:string}[];verification?:Verification[];
  timeline:{id:number; at:number; actor:string; kind:string; note:string; original_language:string; translation:string|null; translation_language:string|null}[];
  feedback:{incident_id:string;cycle:number; outcome:string; rating:number; note:string}[];
  recognition:{points:number; public:number}|null};
export const human = (s:string)=>s.replaceAll('_',' ');
export const dateTime = (n:number)=>new Date(n*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'});
export const errorText = (e:unknown)=>e instanceof Error ? e.message : 'Service unavailable. Please retry.';

export function useTask() {
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  async function run(fn:()=>Promise<void>) {
    setError(''); setBusy(true);
    try { await fn(); } catch(e) { setError(errorText(e)); } finally { setBusy(false); }
  }
  return {busy,error,run};
}

export function saveFile(name:string,data:unknown) {
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  const link=document.createElement('a'); link.href=url;link.download=name;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

export async function readPhoto(file:File,maxMiB=2){
  if(file.size>maxMiB*1024*1024) throw new Error('Choose a file up to '+maxMiB+' MiB.');
  const data=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=()=>reject(new Error('Cannot read photo.'));reader.readAsDataURL(file);
  });
  return data.split(',')[1];
}

export function useTimelineUpdates(id:string|undefined,headers:Record<string,string>,update:(f:(d:Detail|null)=>Detail|null)=>void) {
  const auth=headers.Authorization||'',owner=headers['X-Case-Token']||'';
  useEffect(()=>{
    if(!id)return;
    let active=true;
    const load=async()=>{
      if(document.visibilityState!=='visible')return;
      const h:Record<string,string>=auth?{Authorization:auth}:{'X-Case-Token':owner};
      try {
        const d=await request<Detail>('/cases/'+id+'/timeline',h);
        if(active)update(old=>{
          if(!old||old.case.id!==id||d.case.revision<old.case.revision)return old;
          if(d.case.incident_id!==old.case.incident_id)return d.case.revision>old.case.revision?d:old;
          return d.work.revision>=old.work.revision&&d.timeline.length>=old.timeline.length&&
            d.evidence.length>=old.evidence.length?d:old;
        });
      } catch { /* The explicit refresh action displays network and authorization errors. */ }
    };
    const timer=window.setInterval(load,20000);
    window.addEventListener('triveni-record-updated',load);
    return ()=>{active=false;window.clearInterval(timer);window.removeEventListener('triveni-record-updated',load);};
  },[id,auth,owner,update]);
}
