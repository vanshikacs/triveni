import {departmentName} from '../lib/vera';
import IncidentBrief from '../components/IncidentBrief';
import WhatsAppUpdates from '../components/WhatsAppUpdates';
import StatusAudio from '../components/StatusAudio';
import { useEffect, useRef, useState } from 'react';
import {lazy,Suspense} from 'react';
import {useCaseDirectory} from '../lib/caseDirectory';
import {Assessment} from './CaseAssessment';
import { useInterface, words } from '../lib/interface';
import { Button } from '../components/ui';
import { VerificationForm } from './Oversight';
import { api, headersFor, pathFor, receipts, remember, request, type Ticket } from '../lib/live';

import { dateTime, human, readPhoto, saveFile, type Detail, useTask, useTimelineUpdates } from '../lib/workflow';

const ReceiptMap=lazy(()=>import('./VeraMap'));

export function EvidenceForm({path,headers,done}:{path:string;headers:Record<string,string>;done:(id:string)=>Promise<void>}) {
  const [caption,setCaption]=useState('');
  const [file,setFile]=useState<File|null>(null);
  const [version,setVersion]=useState(0);
  const uploadId=useRef('');
  const task=useTask();
  async function upload(){
    const image=file?await readPhoto(file):undefined;
    uploadId.current ||= crypto.randomUUID();
    const result=await request<{id:string}>(path+'/evidence',headers,{upload_id:uploadId.current,caption,image});
    uploadId.current='';
    setCaption('');setFile(null);setVersion(v=>v+1);await done(result.id);
  }
  return <form className="space-y-2" onSubmit={e=>{e.preventDefault();void task.run(upload);}}>
    <label>Evidence description<input className="field" disabled={task.busy} required minLength={4} maxLength={500} value={caption} onChange={e=>{uploadId.current='';setCaption(e.target.value);}}/></label>
    <label className="block">Photo · JPEG or PNG, up to 2 MiB (optional)<input key={version} className="field" disabled={task.busy} type="file" accept="image/png,image/jpeg" onChange={e=>{uploadId.current='';setFile(e.target.files?.[0]||null);}}/></label>
    <Button type="submit" disabled={task.busy}>Save evidence</Button>{task.error&&<p role="alert">{task.error}</p>}
  </form>;
}

export function RecordView({detail,headers}:{detail:Detail;headers:Record<string,string>}) {
  const [photo,setPhoto]=useState(''),[mapOpen,setMapOpen]=useState(false);
  const task=useTask();
  useEffect(()=>()=>{if(photo) URL.revokeObjectURL(photo);},[photo]);
  const d=detail.case.current;
  const coords=detail.location.match(/GPS\s+(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)/);
  return <div className="space-y-4 min-w-0">
    {headers.Authorization&&<IncidentBrief cid={detail.case.id} token={headers.Authorization} revision={detail.work.revision}/>}
    {headers.Authorization&&<LocalEvidence key={detail.case.id} cid={detail.case.id} token={headers.Authorization.slice(7)}/>}
    {headers.Authorization&&<p>{detail.reporter_reference||'Guest receipt'} · {dateTime(detail.case.received)} · <a className="underline" href={'#review/'+detail.case.id}>Review routing and incident links</a></p>}
    {detail.case.run_info?.suggested_title&&<p><strong>{detail.case.run_info.suggested_title}</strong>{detail.work.status==='new'&&<> · {detail.case.run_info.next_action}</>}</p>}
    {headers['X-Case-Token']&&<WhatsAppUpdates key={detail.case.id} cid={detail.case.id} token={headers['X-Case-Token']}/>}
    {!!detail.required_work?.length&&<section><h3>Required department work</h3>{detail.required_work.map(w=><p key={w.department}>{departmentName(w.department)} · {human(w.state)} · first review {w.due?dateTime(w.due):'pending'}</p>)}</section>}
    {detail.intake_answers?.length?<details><summary>Citizen clarification answers</summary>{detail.intake_answers.map(a=><p key={a.key}>{human(a.key)} · {a.value}</p>)}</details>:null}<StatusAudio cid={detail.case.id} headers={headers} brief={!!headers.Authorization}/>
    <p>Individual case status · <strong className={detail.case_status==='verified'?'status-pill verified':'status-pill'}>{human(detail.case_status)}</strong></p>
    <div className="source-block"><h3 className="source-label">Citizen-reported</h3><blockquote className="border-l-2 border-indigo pl-3 whitespace-pre-wrap">{detail.original_text}</blockquote>
      {detail.intake_source&&<details><summary>Intake details</summary><p>{detail.intake_source.channel} · {detail.intake_source.method} · Location source · {human(detail.intake_source.location_source)}</p>
        {detail.intake_source.preferred_language&&<p>Selected language · {detail.intake_source.preferred_language}</p>}
        {detail.intake_source.original_transcript&&<><h4>Transcript before editing</h4><p>{detail.intake_source.original_transcript}</p></>}
        {detail.intake_source.audio_event&&<a href={'#messages/'+detail.case.id}>Play original recording in the private conversation</a>}</details>}
      <p>{detail.location || detail.case.location_id || 'Location pending verification'}</p>
      {coords&&<a className="underline" rel="noreferrer" target="_blank" href={'https://www.openstreetmap.org/?mlat='+coords[1]+'&mlon='+coords[2]+'#map=16/'+coords[1]+'/'+coords[2]}>Open shared coordinates on OpenStreetMap</a>}</div>
    {detail.case.original&&detail.case.stage==='reviewed'&&<details className="assessment-block"><summary>Original recorded recommendation</summary><p>{detail.case.original.category} · {detail.case.original.urgency} · {detail.case.original.suggested_department||'Routing abstention'}</p><p>{detail.case.original.summary}</p>{detail.case.original.evidence?.map((s,i)=><blockquote key={i}>“{s}”</blockquote>)}</details>}
    {d&&<div className="assessment-block"><h3 className="source-label">{detail.case.stage==='reviewed'?'Officer-reviewed decision':detail.case.run_info?.fallback?'Rules-based assessment':'AI-inferred assessment'}</h3>
      <p>{d.summary}</p><p>{d.category} · {d.urgency} · {d.suggested_department||'Department pending review'}</p>
      {!!d.observations?.length&&<p>AI-observed in the photograph · {d.observations.join(', ')}</p>}
      {d.evidence?.map((v,i)=><blockquote key={i}>“{v}”</blockquote>)}{d.uncertainty?.length?<p>Review flags · {d.uncertainty.map(human).join(', ')}</p>:null}
      {d.clarification_question&&<p>{d.clarification_question}</p>}</div>}
    {(detail.case.safety.length>0||d?.urgency==='P1')&&<div className="rounded bg-alarm-wash p-3"><strong>Emergency incident brief</strong>
      <p>Reported indicators · {detail.case.safety.map(human).join(', ')||'Potential immediate danger'}</p>
      <p>Suggested review desks · {detail.case.emergency_desks?.join(', ')||'Central human review'}</p>
      <p>Official emergency channel · <a className="underline" href="tel:112">Call 112</a>. Dispatch requires contact with the official service.</p></div>}
    <section><h3>Evidence ({detail.evidence.length})</h3>{detail.evidence.map(item=><div key={item.id} className="border-b hairline py-1">
      <p>{item.caption}</p><small>{item.actor==='citizen'?'Citizen-reported':'Officer-recorded'}{item.cycle?' · completion evidence':''}</small>
      {!!item.photo&&<button className="underline ml-2" onClick={()=>void task.run(async()=>{
        const response=await fetch(api+'/cases/'+detail.case.id+'/evidence/'+item.id,{headers,cache:'no-store',signal:AbortSignal.timeout(30000)});
        if(!response.ok) throw new Error('Photo unavailable.'); setPhoto(URL.createObjectURL(await response.blob()));
      })}>View photo</button>}</div>)}{photo&&<><img className="max-h-72" src={photo} alt="Submitted case evidence"/><button className="underline" onClick={()=>setPhoto('')}>Close photo</button></>}{task.error&&<p role="alert">{task.error}</p>}</section>
    {d&&<details onToggle={e=>setMapOpen(e.currentTarget.open)}><summary>Incident location map</summary>{mapOpen&&<Suspense fallback={<p>Loading map…</p>}><ReceiptMap selected={detail.case.incident_id} caseId={detail.case.id} ownerView={!headers.Authorization} token={headers.Authorization?.replace(/^Bearer /,'')} onPick={()=>{}} rows={[{incident_id:detail.case.incident_id,pin:d.reported_position||null,category:detail.case.safety.includes('road_collision')?'accident':d.category,priority:d.urgency}]}/></Suspense>}</details>}
    <Assessment detail={detail}/><nav className="context-tabs" aria-label="Complaint actions"><a href={(headers.Authorization?'#map/'+detail.case.incident_id:'#locations/'+detail.case.id)}>Incident Map</a><a href={'#messages/'+detail.case.id}>{headers.Authorization?'Messages':'Chat / JanVaani'}</a><a href={'#messages/'+detail.case.id+'/room'}>Voice and video</a></nav>
    <section className="timeline-section"><h3>Case timeline</h3><p className="text-sm text-muted">Case messages and staff interpretation refresh every 20 seconds.</p>
      <ol className="event-stream"><li>{dateTime(detail.case.received)} · Citizen report received</li>{detail.timeline.map(e=><li key={e.id} className="border-l-2 border-line pl-3">
        <strong>{human(e.kind)}</strong> · {e.actor}<p>{e.note}</p>
        {e.translation&&<p>Staff interpretation ({e.translation_language}) · {e.translation}</p>}
        <small>{dateTime(e.at)} · {e.original_language}</small></li>)}</ol></section>
    {!!detail.feedback.length&&<section id="case-feedback" tabIndex={-1}><h3>Citizen feedback</h3>{detail.feedback.map(f=><p key={f.incident_id+f.cycle}>{f.incident_id!==detail.case.incident_id?'Previous incident · ':''}Repair {f.cycle} · {f.outcome} · {f.rating}/5 · {f.note}</p>)}</section>}
  </div>;
}

function CitizenCase({ticket}:{ticket:Ticket}){
  const path=pathFor(ticket),headers=headersFor(ticket),task=useTask();
  const [detail,setDetail]=useState<Detail|null>(null);
  const [feedbackNote,setFeedbackNote]=useState(''),[rating,setRating]=useState('4'),[outcome,setOutcome]=useState('confirmed');
  const load=async()=>setDetail(await request<Detail>(path+'/timeline',headers));
  useEffect(()=>{let alive=true;void task.run(async()=>{const d=await request<Detail>(path+'/timeline',headersFor(ticket));if(alive)setDetail(d);});return()=>{alive=false;};},[path,ticket.token]); // eslint-disable-line react-hooks/exhaustive-deps
  useTimelineUpdates(detail?.case.id,headers,setDetail);
  const latest=detail?.feedback.find(f=>f.incident_id===detail.case.incident_id&&f.cycle===detail.work.cycle);
  return <article className="panel p-5 space-y-4"><div className="flex flex-wrap justify-between gap-3"><div><h2>{detail?.original_text?.slice(0,90)||'Complaint receipt'}</h2><details><summary>Reference · TC-…{path.slice(-8)}</summary><code className="break-all">{path.slice(7)}</code> <button className="quiet-btn" onClick={()=>void task.run(()=>navigator.clipboard.writeText(path.slice(7)))}>Copy full reference</button></details></div><Button disabled={task.busy} onClick={()=>void task.run(load)}>Refresh timeline</Button></div>
    {task.error&&<p role="alert">{task.error}</p>}{!detail&&task.busy&&<p role="status">Loading record…</p>}
    {detail&&<><p>Incident status · <strong>{human(detail.children?.length?detail.case_status:detail.work.status)}</strong> · {detail.work.assignee||'Awaiting assignment'}</p>
      {detail.case.current?.urgency==='P1'&&<p>Only share information you already have from a safe place. You can confirm the outcome remotely.</p>}
      <VerificationForm cid={detail.case.id} headers={headers} history={detail.verification||[]} citizen done={load}/>
      {detail.children?.length? <section className="child-ticket-list"><h3>Department tickets · {human(detail.case_status)}</h3>{detail.children.map(child=><details key={child.id}><summary>{child.category} · {child.department||'Department review'} · {human(child.status)}</summary><CitizenCase ticket={{request_id:child.id.slice(3),token:ticket.token}}/></details>)}</section>:null}
      <RecordView detail={detail} headers={headers}/>
      <details><summary>Add evidence or photo</summary><EvidenceForm path={path} headers={headers} done={load}/></details>
      {['awaiting_feedback','verified','reopened'].includes(detail.work.status)&&latest?.outcome!=='disputed'&&<form className="panel p-3 space-y-2" onSubmit={e=>{e.preventDefault();void task.run(async()=>{
         await request(path+'/feedback',headers,{cycle:detail.work.cycle,rating:Number(rating),outcome:latest?'disputed':outcome,note:feedbackNote});setFeedbackNote('');await load();
       });}}>
        <h3>Review repair {detail.work.cycle}</h3>{!latest&&<label>Resolution<select className="field" value={outcome} onChange={e=>setOutcome(e.target.value)}><option value="confirmed">Problem resolved</option><option value="disputed">Problem persists · reopen</option></select></label>}
        <label>Satisfaction (1–5)<select className="field" value={rating} onChange={e=>setRating(e.target.value)}>{[1,2,3,4,5].map(n=><option key={n}>{n}</option>)}</select></label>
        <label>Resolution feedback<textarea className="field" required={!!latest||outcome==='disputed'} maxLength={600} value={feedbackNote} onChange={e=>setFeedbackNote(e.target.value)}/></label>
        <Button disabled={task.busy}>{latest?'Dispute and reopen':'Submit feedback'}</Button></form>}
      {detail.recognition&&<section className="panel p-3"><h3>Jan Samman · Verified contributor</h3><p>{detail.recognition.points} demonstration points · 1 reviewed contribution</p>
        <label><input type="checkbox" checked={!!detail.recognition.public} disabled={task.busy} onChange={e=>{const value=e.target.checked;void task.run(async()=>{await request(path+'/recognition-consent',headers,{public:value});await load();});}}/> Include this contribution in the anonymous public district count</label></section>}
    </>}</article>;
}

export default function CaseHistory({chosen}:{chosen?:string}){
 const {locale}=useInterface(),task=useTask(),[items,setItems]=useState(receipts);
 useEffect(()=>{
   const refresh=()=>setItems(receipts());
   window.addEventListener('triveni-wallet-updated',refresh);
   window.addEventListener('triveni-account',refresh);
   return ()=>{window.removeEventListener('triveni-wallet-updated',refresh);window.removeEventListener('triveni-account',refresh);};
 },[]);
 const [selected,setSelected]=useState(()=>chosen?(receipts().find(t=>pathFor(t).slice(7)===chosen)?.request_id||chosen.slice(3)):receipts()[0]?.request_id||'');
 const direct=items.find(t=>t.request_id===selected);
 const directory=useCaseDirectory(undefined,!chosen||!direct),child=directory.rows.find(r=>r.id===chosen);
 const ticket=direct||(child&&selected===chosen?.slice(3)?{request_id:selected,token:child.headers['X-Case-Token']}:undefined);
 return <section className="citizen-page ops space-y-4"><h1>{words(locale,'My Complaints','मेरी शिकायतें')}</h1>
    <p>Receipts stay in this browser tab. Save a private receipt to reopen your case on another device. Anyone with that file can access the case.</p>
    {!!items.length&&!chosen&&<div className="receipt-cards">{items.map(t=>{const id=pathFor(t).slice(7),r=directory.rows.find(x=>x.id===id);return <article key={t.request_id}><h2>{human(r?.title||'Complaint receipt')}</h2><a href={'#history/'+id}>{id}</a>{r&&<><p>{departmentName(r.department)} · {human(r.status)}</p>{r.received&&<small>{dateTime(r.received)} · {Math.max(0,Math.floor((Date.now()/1000-r.received)/3600))} hours elapsed</small>}<p>{r.update}</p><p>Next · {r.workStatus==='awaiting_feedback'?'Review the repair evidence':r.workStatus==='verified'?'Reopen if the issue returns':'Check department updates'}</p></>}<StatusAudio cid={id} headers={headersFor(t)}/></article>})}</div>}
    <div className="flex flex-wrap items-end gap-3">{!!items.length&&<label>Saved complaint<select className="field" value={selected} onChange={e=>{setSelected(e.target.value);location.hash="#history/TC-"+e.target.value.replaceAll("-","");}}>{child&&!items.some(t=>t.request_id===selected)&&<option value={selected}>{child.id}</option>}{items.map(t=><option key={t.request_id} value={t.request_id}>{pathFor(t).slice(7)}</option>)}</select></label>}
      {direct&&!direct.account&&<Button onClick={()=>saveFile('triveni-private-receipt.json',direct)}>Save private receipt</Button>}
      {direct?.account&&<p>Saved to your private account. Sign in to recover this complaint on another device.</p>}
      <label>Open private receipt<input type="file" accept=".json" className="field" onChange={e=>{const file=e.target.files?.[0];if(file)void task.run(async()=>{
        if(file.size>4096)throw new Error('Invalid receipt file.');const t=JSON.parse(await file.text()) as Ticket;
        if(!/^[0-9a-f-]{36}$/i.test(t.request_id)||typeof t.token!=='string'||t.token.length>160)throw new Error('Invalid receipt file.');
        await request(pathFor(t),headersFor(t));remember(t);setItems(receipts());setSelected(t.request_id);location.hash='#history/'+pathFor(t).slice(7);
      });}}/></label></div>
    {directory.error&&<p role="alert">{directory.error} <button onClick={directory.retry}>Retry</button></p>}{task.error&&<p role="alert">{task.error}</p>}{ticket?<CitizenCase key={selected} ticket={ticket}/>:directory.busy&&chosen?<p role="status">Looking up your receipt…</p>:<p>{chosen?'This complaint needs its private receipt.':'No saved complaints in this tab.'} <a href="#report">Report an issue</a></p>}

 {chosen&&!ticket&&/^TC-[0-9a-f]{32}$/.test(chosen)&&<a href="#profile" onClick={()=>workspaceSession.setItem('triveni-receipt-return',chosen)}>Sign in to recover this receipt</a>}
 <a className="quiet-btn" href="#samman">Jan Samman · contribution history →</a></section>;
}
import {LocalEvidence} from './Community';
import {workspaceSession} from '../lib/workspace';
