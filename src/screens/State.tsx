import { useEffect, useState } from 'react';
import Drishti from './Drishti';
import { request } from '../lib/live';
import { Button } from '../components/ui';
import { dateTime, human, saveFile, useTask } from '../lib/workflow';

type Audit={seq:number;case_id:string;at:number;actor:string;action:string;payload:Record<string,unknown>};
type Stats={complaints:number;incidents:number;pending:number;verified:number;overdue:number;abstentions:number;awaiting_review:number;
  demo_repair_hours:number;jurisdictions:Record<string,number>;geography:Record<string,number>;priority:Record<string,number>;backlog:Record<string,number>;recurring:{area:string;category:string;incidents:number}[];
  performance:Record<string,Record<string,number|null>>;corrections:Record<string,Record<string,number>>;health:Record<string,string>};
type Example={decision_seq:number;category:string;department:string;location_id:string;assets:string[]};
type Rule={version:number;example_seq:number;status:string};

export function AuditSearch({token}:{token:string}) {
  const [q,setQ]=useState(''),[actor,setActor]=useState(''),[entity,setEntity]=useState(''),[from,setFrom]=useState(''),[to,setTo]=useState('');
  const [rows,setRows]=useState<Audit[]>([]),[searched,setSearched]=useState(false);
  const task=useTask();
  async function search(more=false) {
    const params=new URLSearchParams({q,actor_filter:actor,entity});
    if(from)params.set('since',String(new Date(from).getTime()/1000));if(to)params.set('until',String(new Date(to).getTime()/1000));
    if(more&&rows.length)params.set('before_seq',String(rows.at(-1)!.seq));
    const found=await request<Audit[]>('/officer/audit?'+params,{Authorization:'Bearer '+token});setRows(more?[...rows,...found]:found);setSearched(true);
  }
  return <section className="panel p-4 space-y-3"><h2>Audit explorer</h2>
    <form className="flex flex-wrap gap-2 items-end" onSubmit={e=>{e.preventDefault();void task.run(()=>search());}}>
      <label>Event or case<input className="field" value={q} onChange={e=>setQ(e.target.value)}/></label>
      <label>Actor<input className="field" value={actor} onChange={e=>setActor(e.target.value)}/></label>
      <label>Entity ID or type<input className="field" value={entity} onChange={e=>setEntity(e.target.value)}/></label>
      <label>From<input className="field" type="datetime-local" value={from} onChange={e=>setFrom(e.target.value)}/></label>
      <label>Until<input className="field" type="datetime-local" value={to} onChange={e=>setTo(e.target.value)}/></label>
      <Button disabled={task.busy}>Search audit</Button></form>
    {task.error&&<p role="alert">{task.error}</p>}{searched&&!rows.length&&<p>No matching events.</p>}
    {!!rows.length&&<><Button disabled={task.busy} onClick={()=>void task.run(async()=>{const data=await request('/officer/export',{Authorization:'Bearer '+token},{kind:'audit',ids:rows.map(r=>String(r.seq))});saveFile('triveni-audit.json',data);})}>Export displayed events ({rows.length})</Button>
      <div className="max-h-96 overflow-y-auto">{rows.map(r=><details className="border-b hairline py-1" key={r.seq}><summary>#{r.seq} · {human(r.action)} · {r.actor} · {dateTime(r.at)}</summary>
        <dl className="audit-fields">{Object.entries({'Case':r.case_id,'Actor / role':r.actor+' / '+(r.payload.role||r.actor),'Decision source':r.payload.source,'Entity':r.payload.entity_id||r.case_id,'Previous state':r.payload.previous,'Updated state':r.payload.decision,'Correction reason':r.payload.reason||r.payload.reason_ref,'Evidence':r.payload.evidence_refs}).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value==null?'—':typeof value==='object'?JSON.stringify(value):String(value)}</dd></div>)}</dl><a className="review-link" href={'#desk/'+r.case_id}>Open case and referenced field notes →</a><details><summary>Raw event</summary><pre className="text-xs whitespace-pre-wrap break-all">{JSON.stringify(r.payload,null,2)}</pre></details></details>)}</div>
      {rows.length%200===0&&<Button onClick={()=>void task.run(()=>search(true))}>Load older events</Button>}</>}
  </section>;
}
function Counts({items}:{items:Record<string,number|string|null>}) {
  return <dl>{Object.entries(items).map(([k,v])=><div key={k} className="flex justify-between gap-3 border-b hairline py-1"><dt>{human(k)}</dt><dd>{v??'Awaiting data'}</dd></div>)}</dl>;
}
export default function State({token}:{token:string}){
  const [stats,setStats]=useState<Stats|null>(null),[examples,setExamples]=useState<Example[]>([]),[rules,setRules]=useState<Rule[]>([]);
  const task=useTask();
  async function load(t=token){
    const headers={Authorization:'Bearer '+t};
    const [s,e,r]=await Promise.all([request<Stats>('/state',headers),request<Example[]>('/officer/examples',headers),request<Rule[]>('/officer/routing-changes',headers)]);
    setStats(s);setExamples(e);setRules(r);
  }
  useEffect(()=>{void task.run(()=>load());},[token]); // eslint-disable-line react-hooks/exhaustive-deps
  return <section className="ops citizen-page space-y-4"><div className="page-title"><div><div className="eyeline">STATE OVERSIGHT</div><h1>State command centre</h1></div><Button disabled={task.busy} onClick={()=>void task.run(()=>load())}>Refresh state totals</Button></div>
    {stats&&<>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">{Object.entries({Complaints:stats.complaints,Incidents:stats.incidents,Pending:stats.pending,'Verified resolutions':stats.verified}).map(([k,v])=><div className="panel p-4" key={k}><div>{k}</div><strong className="text-3xl text-indigo">{v}</strong></div>)}</div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">{Object.entries({'Department backlog':stats.backlog,'Incidents by district':stats.geography,'Incidents by jurisdiction':stats.jurisdictions,'Incidents by priority':stats.priority,'Review queue':{overdue_first_review:stats.overdue,unrouted_cases:stats.abstentions,awaiting_review:stats.awaiting_review},'Service status':stats.health}).map(([title,values])=><section className="panel p-4" key={title}><h2>{title}</h2>{Object.keys(values).length?<Counts items={values}/>:<p>No records yet.</p>}</section>)}</div>
      <section className="panel p-4"><h2>Department performance</h2><p>Routine repairs have a {stats.demo_repair_hours}-hour demonstration target. Demo rankings combine incident-weighted citizen ratings, verified repairs and reopening history.</p>
        {Object.entries(stats.performance).sort(([a,x],[b,y])=>(x.demo_rank??Infinity)-(y.demo_rank??Infinity)||a.localeCompare(b)).map(([desk,data])=><details key={desk}><summary>{data.demo_rank?'Demo rank '+data.demo_rank:'Unranked'} · {desk} · {data.incidents} incidents</summary><Counts items={data}/></details>)}</section>
      <section className="panel p-4"><h2>Recurring issues</h2><p>Two or more distinct incidents of the same category and area.</p>{stats.recurring.map(r=><p key={r.area+r.category}>{r.area} · {r.category} · {r.incidents}</p>)}
      {!stats.recurring.length&&<p>No recurring location/category pairs.</p>}</section>
      <section className="panel p-4"><h2>Reviewed corrections and routing rules</h2>{Object.entries(stats.corrections).map(([k,v])=><details key={k}><summary>{human(k)}</summary><Counts items={v}/></details>)}
        {!examples.length&&<p>No approved routing examples.</p>}{examples.map(e=>{const r=rules.find(i=>i.example_seq===e.decision_seq);
          const next=!r?'propose':r.status==='proposed'?'activate':r.status==='active'?'retire':'';
          return <div className="border-b hairline py-2" key={e.decision_seq}>#{e.decision_seq} · {e.category} → {e.department} · {e.location_id} · {e.assets.join(', ')} {r&&<strong> v{r.version} {r.status}</strong>}
            {next&&<Button disabled={task.busy} onClick={()=>void task.run(async()=>{await request('/officer/routing-changes/'+e.decision_seq,{Authorization:'Bearer '+token},{action:next});await load();})}>{next} routing rule</Button>}</div>;})}</section>
      <Drishti token={token}/><AuditSearch token={token}/>
    </>}{task.error&&<p role="alert">{task.error}</p>}</section>;
}
