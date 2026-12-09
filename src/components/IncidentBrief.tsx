import {useEffect,useState} from 'react';
import {api,request} from '../lib/live';
import {dateTime,human} from '../lib/workflow';
import {DeliveryHistory,type WhatsAppUpdate} from './WhatsAppUpdates';
type Version={version:number;created:number;kind?:string};
type Delivery={id:number;case_id:string;event:string;state:string;ack:number|null};
export default function IncidentBrief({cid,token,revision}:{cid:string;token:string;revision:number}){
  const [open,expand]=useState(false),[versions,save]=useState<Version[]>([]),[jobs,list]=useState<Delivery[]>([]),[error,fail]=useState(''),[attempt,retry]=useState(0);
  const path='/officer/cases/'+cid+'/briefs';
  const [updates,setUpdates]=useState<WhatsAppUpdate[]>([]),[waError,setWaError]=useState('');
  useEffect(()=>{
    if(!open)return;
    const controller=new AbortController();
    const refresh=()=>request<WhatsAppUpdate[]>('/janvaani/twilio/officer/cases/'+cid+'/deliveries',{Authorization:token},undefined,controller.signal)
      .then(items=>{if(!controller.signal.aborted){setUpdates(items);setWaError('');}})
      .catch(()=>{if(!controller.signal.aborted)setWaError('WhatsApp delivery history unavailable.');});
    setUpdates([]);void refresh();const timer=setInterval(refresh,15000);
    return ()=>{clearInterval(timer);controller.abort();};
  },[open,cid,token,revision]);
  useEffect(()=>{let active=true;if(open)Promise.all([request<Version[]>(path,{Authorization:token}),request<Delivery[]>('/officer/notifications?case_id='+encodeURIComponent(cid),{Authorization:token})]).then(([v,j])=>{if(active){save(v);list(j.filter(x=>x.case_id===cid));fail('');}}).catch(()=>active&&fail('Brief history unavailable.'));return()=>{active=false;};},[open,cid,path,token,revision,attempt]);
  async function pdf(v:number,view:boolean){
    const win=view?window.open('about:blank','_blank'):null;if(win)win.opener=null;
    try{const r=await fetch(api+path+'/'+v,{headers:{Authorization:token},cache:'no-store'});
      if(!r.ok||!r.headers.get('content-type')?.includes('application/pdf'))throw Error();
      const url=URL.createObjectURL(await r.blob());
      if(win)win.location.replace(url);else{const link=document.createElement('a');link.href=url;link.download=cid+'-v'+v+'.pdf';link.click();}
      setTimeout(()=>URL.revokeObjectURL(url),120000);
    }catch{win?.close();fail('The PDF could not be loaded. Please retry.');}
  }
  return <details onToggle={e=>expand(e.currentTarget.open)}><summary>Department PDF and delivery history</summary>
    {error&&<p role="alert">{error} <button onClick={()=>retry(n=>n+1)}>Retry</button></p>}
    <h4>Citizen WhatsApp delivery</h4>{waError?<p role="alert">{waError}</p>:<DeliveryHistory updates={updates}/>}
    {versions.map(v=><p key={v.version}>{v.kind||"Incident brief"} · Version {v.version} · {dateTime(v.created)} <button onClick={()=>void pdf(v.version,true)}>View PDF</button> · <button onClick={()=>void pdf(v.version,false)}>Download PDF</button></p>)}
    {open&&!versions.length&&!error&&<p>A department assignment is needed for a brief.</p>}
    {jobs.map(j=><p key={j.id}>{human(j.event)} · {['sandbox_delivered','awaiting_email_configuration'].includes(j.state)?'In-app only · email unconfigured':human(j.state)} · {j.ack?'Department acknowledged':'Awaiting department acknowledgment'} {['failed','provider_bounced','awaiting_email_configuration'].includes(j.state)&&<button onClick={()=>void request('/officer/notifications/'+j.id+'/retry',{Authorization:token},{}).then(()=>retry(n=>n+1)).catch(()=>fail('Retry could not be queued.'))}>Retry delivery</button>}</p>)}</details>;
}
