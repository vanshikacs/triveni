import { useEffect, useRef, useState } from 'react';
import RelayRoom from './RelayRoom';
import { PublicOutcomes } from './Impact';
import { useInterface, words } from '../lib/interface';
import { Button } from '../components/ui';
import { VerificationForm } from './Oversight';
import { api, headersFor, pathFor, receipts, remember, request, type Ticket } from '../lib/live';

import { dateTime, human, readPhoto, saveFile, type Detail, useTask, useTimelineUpdates } from '../lib/workflow';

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
  const [photo,setPhoto]=useState('');
  const task=useTask();
  useEffect(()=>()=>{if(photo) URL.revokeObjectURL(photo);},[photo]);
  const d=detail.case.current;
  const coords=detail.location.match(/GPS\s+(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)/);
  return <div className="space-y-4 min-w-0">
    <p>Individual case status · <strong className={detail.case_status==='verified'?'status-pill verified':'status-pill'}>{human(detail.case_status)}</strong></p>
    <div className="source-block"><h3 className="source-label">Citizen-reported</h3><blockquote className="border-l-2 border-indigo pl-3 whitespace-pre-wrap">{detail.original_text}</blockquote>
      <p>{detail.location || detail.case.location_id || 'Location pending verification'}</p>
      {coords&&<a className="underline" rel="noreferrer" target="_blank" href={'https://www.openstreetmap.org/?mlat='+coords[1]+'&mlon='+coords[2]+'#map=16/'+coords[1]+'/'+coords[2]}>Open shared coordinates on OpenStreetMap</a>}</div>
    {detail.case.original&&detail.case.stage==='reviewed'&&<details className="assessment-block"><summary>Original recorded recommendation</summary><p>{detail.case.original.category} · {detail.case.original.urgency} · {detail.case.original.suggested_department||'Routing abstention'}</p><p>{detail.case.original.summary}</p>{detail.case.original.evidence?.map((s,i)=><blockquote key={i}>“{s}”</blockquote>)}</details>}
    {d&&<div className="assessment-block"><h3 className="source-label">{detail.case.stage==='reviewed'?'Officer-reviewed decision':detail.case.run_info?.fallback?'Rules-based assessment':'AI-inferred assessment'}</h3>
      <p>{d.summary}</p><p>{d.category} · {d.urgency} · {d.suggested_department||'Department pending review'}</p>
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
    {(detail.case.safety.length>0||d?.urgency==='P1')&&<RelayRoom key={detail.case.id} cid={detail.case.id} headers={headers}/>}
    <section className="timeline-section"><h3>RELAY · messages and timeline</h3><p className="text-sm text-muted">Case messages and staff interpretation refresh every 20 seconds.</p>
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
  const [note,setNote]=useState(''),[feedbackNote,setFeedbackNote]=useState(''),[rating,setRating]=useState('4'),[outcome,setOutcome]=useState('confirmed');
  const load=async()=>setDetail(await request<Detail>(path+'/timeline',headers));
  useEffect(()=>{let alive=true;void task.run(async()=>{const d=await request<Detail>(path+'/timeline',headersFor(ticket));if(alive)setDetail(d);});return()=>{alive=false;};},[path,ticket.token]); // eslint-disable-line react-hooks/exhaustive-deps
  useTimelineUpdates(detail?.case.id,headers,setDetail);
  const latest=detail?.feedback.find(f=>f.incident_id===detail.case.incident_id&&f.cycle===detail.work.cycle);
  return <article className="panel p-5 space-y-4"><div className="flex flex-wrap justify-between gap-3"><h2 className="break-all">{path.slice(7)}</h2><Button disabled={task.busy} onClick={()=>void task.run(load)}>Refresh timeline</Button></div>
    {task.error&&<p role="alert">{task.error}</p>}{!detail&&task.busy&&<p role="status">Loading record…</p>}
    {detail&&<><p>Incident status · <strong>{human(detail.children?.length?detail.case_status:detail.work.status)}</strong> · {detail.work.assignee||'Awaiting assignment'}</p>
      <VerificationForm cid={detail.case.id} headers={headers} history={detail.verification||[]} citizen done={load}/>
      {detail.children?.length? <section><h3>Department tickets · {human(detail.case_status)}</h3>{detail.children.map(child=><details key={child.id}><summary>{child.category} · {child.department||'Department review'} · {human(child.status)}</summary><CitizenCase ticket={{request_id:child.id.slice(3),token:ticket.token}}/></details>)}</section>:null}
      <RecordView detail={detail} headers={headers}/>
      <details><summary>Add evidence or photo</summary><EvidenceForm path={path} headers={headers} done={load}/></details>
      <form className="space-y-2" onSubmit={e=>{e.preventDefault();void task.run(async()=>{await request(path+'/message',headers,{note});setNote('');await load();});}}>
        <label>Reply or add an update<textarea required maxLength={800} className="field" value={note} onChange={e=>setNote(e.target.value)}/></label>
        <Button disabled={task.busy}>Send update</Button></form>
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

export default function CaseHistory({recognitionOnly=false}:{recognitionOnly?:boolean}){
  const {locale,staff}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi);
  const [items,setItems]=useState(receipts),[selected,setSelected]=useState(()=>receipts()[0]?.request_id||'');
  const [honours,setHonours]=useState<Record<string,number>|null>(null);
  const [contributions,setContributions]=useState<{id:string;points:number}[]|null>(null);
  async function contributionsInWallet(){
    const verified:{id:string;points:number}[]=[];
    for(const t of items){
      const d=await request<Detail>(pathFor(t)+'/timeline',headersFor(t));
      if(d.recognition)verified.push({id:d.case.id,points:d.recognition.points});
    }
    setContributions(verified);setHonours(await request<Record<string,number>>('/recognition',{}));
  }
  const task=useTask();
  useEffect(()=>{if(recognitionOnly)void task.run(async()=>setHonours(await request<Record<string,number>>('/recognition',{})));},[recognitionOnly]); // eslint-disable-line react-hooks/exhaustive-deps
  const ticket=items.find(i=>i.request_id===selected);
  return <section className="citizen-page ops space-y-4"><div className="eyeline"><span className="mini-rule"/>{t('CITIZEN SERVICES','नागरिक सेवाएँ')}</div><h1>{recognitionOnly?t('Jan Samman','जन सम्मान'):t('My complaints','मेरी शिकायतें')}</h1>
    {!recognitionOnly&&<>
    <p>Receipts stay in this browser tab. Save a private receipt to reopen your case on another device. Anyone with that file can access the case.</p>
    <div className="flex flex-wrap items-end gap-3">{!!items.length&&<label>Saved complaint<select className="field" value={selected} onChange={e=>setSelected(e.target.value)}>{items.map(t=><option key={t.request_id} value={t.request_id}>{pathFor(t).slice(7)}</option>)}</select></label>}
      {ticket&&<Button onClick={()=>saveFile('triveni-private-receipt.json',ticket)}>Save private receipt</Button>}
      <label>Open private receipt<input type="file" accept=".json" className="field" onChange={e=>{const file=e.target.files?.[0];if(file)void task.run(async()=>{
        if(file.size>4096)throw new Error('Invalid receipt file.');const t=JSON.parse(await file.text()) as Ticket;
        if(!/^[0-9a-f-]{36}$/i.test(t.request_id)||typeof t.token!=='string'||t.token.length>160)throw new Error('Invalid receipt file.');
        await request(pathFor(t),headersFor(t));remember(t);setItems(receipts());setSelected(t.request_id);
      });}}/></label></div>
    {task.error&&<p role="alert">{task.error}</p>}{ticket?<CitizenCase key={selected} ticket={ticket}/>:<p>No saved complaints in this tab. <a href="#report">Report an issue</a></p>}
    </>}{recognitionOnly&&task.error&&<p role="alert">{task.error} <button className="underline" onClick={()=>void task.run(async()=>setHonours(await request('/recognition',{})))}>Retry</button></p>}
    {recognitionOnly&&<PublicOutcomes/>}
    {recognitionOnly&&staff&&<a href="#desk" className="quiet-btn">Review verified contributions in the workspace →</a>}
    {recognitionOnly&&!!items.length&&<section className="panel p-4"><h2>My contribution history</h2><Button disabled={task.busy} onClick={()=>void task.run(contributionsInWallet)}>Check verified contributions</Button>
      {contributions&&<><p>{contributions.length} verified contributions across the receipts in this tab</p>{contributions.map(c=><article key={c.id} className="recognition-certificate"><h3>Jan Samman · Certificate of appreciation</h3><p>Verified civic contributor · {c.points} demonstration points</p><p className="break-all">{c.id}</p><small>TRIVENI prototype acknowledgement</small></article>)}{contributions.length>0&&<Button onClick={()=>window.print()}>Print my appreciation certificates</Button>}</>}</section>}
    {recognitionOnly?<section className="service-card"><h2>Jan Samman · district recognition</h2><p>Verified civic contributions shared with consent. Government incentives are proposed.</p>{honours===null?(task.busy?<p>Loading recognition…</p>:null):Object.entries(honours).length?Object.entries(honours).map(([k,v])=><p key={k}>{k} · {v}</p>):<p>No public contributions yet.</p>}</section>:<a className="quiet-btn" href="#samman">Jan Samman · contribution history →</a>}
  </section>;
}
