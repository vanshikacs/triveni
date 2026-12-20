import {TechnicalReports} from './Support';
import DatabaseOverview from './DatabaseOverview';
import { useEffect, useState } from 'react';
import { Activity, ArrowRight, ClipboardList, Download, Landmark, ListChecks, RefreshCw, Siren } from 'lucide-react';
import type { Staff } from '../lib/interface';
import { useInterface, words } from '../lib/interface';
import { request } from '../lib/live';
import { human, saveFile, useTask, dateTime } from '../lib/workflow';
import { AuditSearch } from './State';
import Drishti from './Drishti';
import directory from '../../data/department_directory.json';

type Row={incident_id:string;department:string|null;summary:string;cases:string[];status:string;priority:string;area:string|null;overdue:boolean;first_review:number|null};
type Event={seq:number;at:number;action:string;actor:string;case_id:string};
export default function WorkspaceViews({view,staff}:{view:string;staff:Staff}){
  const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);
  const [rows,setRows]=useState<Row[]>([]),[events,setEvents]=useState<Event[]>([]),[ready,setReady]=useState(false);
  const [health,setHealth]=useState<{ok:boolean;llm_configured:boolean}|null>(null),[q,setQ]=useState('');
  const task=useTask(),headers={Authorization:'Bearer '+staff.token};
  async function load(){
    if(view==='health'){setHealth(null);setReady(false);setHealth(await request('/health',{}));}
    else if(view==='updates')setEvents(await request('/officer/audit',headers));
    else if(view==='overview'||view==='reports')setRows(await request('/officer/incidents',headers));
    setReady(true);
  }
  useEffect(()=>{void task.run(load);const update=()=>{if(document.visibilityState==='visible')void task.run(load);};
    if(!['updates','overview','reports'].includes(view))return;
    window.addEventListener('triveni-record-updated',update);
    const timer=setInterval(update,20000);
    return()=>{clearInterval(timer);window.removeEventListener('triveni-record-updated',update);};
  },[view,staff.token]); // eslint-disable-line react-hooks/exhaustive-deps
  if(view==='audit')return <div className="citizen-page"><div className="eyeline">GOVERNANCE</div><h1>{t('Audit logs','ऑडिट लॉग')}</h1><AuditSearch token={staff.token}/></div>;
  const titles:Record<string,string>={overview:t('Command Center','नियंत्रण केंद्र'),reports:t('Incident reports','घटना रिपोर्ट'),health:t('System health','सेवा स्थिति'),authorities:t('Authorities','प्राधिकरण'),updates:t('Live updates','नवीनतम अपडेट')};
  const list=rows.filter(r=>[r.summary,r.area,r.department,r.incident_id].join(' ').toLowerCase().includes(q.toLowerCase()));
  return <section className="citizen-page ops"><div className="page-title"><div><div className="eyeline"><span className="mini-rule"/>{t('OPERATIONS','संचालन')}</div><h1>{titles[view]}</h1></div>{view!=='authorities'&&<button className="quiet-btn" disabled={task.busy} onClick={()=>void task.run(load)}><RefreshCw size={16}/>{t('Refresh','रीफ़्रेश')}</button>}</div>
    {task.error&&<p role="alert">{task.error}</p>}{!ready&&task.busy&&<p role="status">Loading records…</p>}
    {view==='authorities'?<><label>Find an authority<input className="field" value={q} onChange={e=>setQ(e.target.value)} placeholder="Department, jurisdiction or category"/></label><p>Demonstration routing directory · first-review targets</p><div className="authority-grid">{directory.departments.filter(d=>JSON.stringify(d).toLowerCase().includes(q.toLowerCase())).map(d=><article className="service-card" key={d.id}><Landmark/><h2>{d.name}</h2><p>{d.issue_categories.join(' · ')} · {d.jurisdictions.join(' / ')}</p><p>{d.demo_first_review_hours}h to first review</p><small>Escalation · {d.escalation_authority}</small></article>)}</div></>:
    view==='health'&&health?<div className="authority-grid">{[['Backend',health.ok?'Available':'Unavailable'],['AI service',health.llm_configured?'Provider configured':'Limited rules fallback'],['RELAY','Staff text and manual interpretation']].map(([key,v])=><article className="service-card" key={key}><Activity/><h2>{key}</h2><p>{v}</p></article>)}</div>:
    view==='updates'?<section className="panel p-5"><p>Recent authorized events · refreshes every 20 seconds</p>{ready&&!events.length&&<p>No events recorded yet.</p>}<ol className="event-stream">{events.slice(0,40).map(e=><li key={e.seq}><time>{dateTime(e.at)}</time><strong>{human(e.action)}</strong><span>{e.actor}</span><a href={'#desk/'+e.case_id}>View case →</a></li>)}</ol></section>:ready&&<>
      <div className="metric-grid">{[[ClipboardList,'Citizen complaints',rows.reduce((n,r)=>n+r.cases.length,0)],[ListChecks,'Unique incidents',rows.length],[Siren,'Priority incidents',rows.filter(r=>r.priority==='P1').length],[Activity,'Overdue review',rows.filter(r=>r.overdue&&!r.first_review).length]].map(([Icon,name,value])=>{const Glyph=Icon as typeof Activity;return <article key={String(name)}><Glyph size={19}/><strong>{String(value)}</strong><span>{String(name)}</span></article>;})}</div>
      <section className="panel p-5 space-y-3"><div className="page-title"><h2>{view==='reports'?'Incident report register':'Department work items'}</h2>{view==='reports'&&<button className="quiet-btn" disabled={task.busy||!list.length} onClick={()=>void task.run(async()=>{const data=await request('/officer/export',headers,{kind:'incidents',ids:list.map(r=>r.incident_id)});saveFile('triveni-scoped-incidents.json',data);})}><Download size={15}/>Export displayed</button>}</div>
      <label>Search incidents<input className="field" value={q} onChange={e=>setQ(e.target.value)}/></label>{!list.length&&<p>No matching incidents.</p>}{list.map(r=><a className="report-row" href={'#desk/'+r.cases[0]} key={r.incident_id}><span className={'status-pill '+(r.priority==='P1'?'critical':'')}>{r.priority}</span><div><strong>{r.summary}</strong><small>{r.area||'Area unverified'} · {r.cases.length} case(s) · {human(r.status)}</small></div><ArrowRight size={17}/></a>)}</section></>}
    {view==='health'&&staff.role==='reviewer'&&<><DatabaseOverview token={staff.token}/><TechnicalReports token={staff.token}/></>}
    {view==='reports'&&<Drishti token={staff.token}/>}
  </section>;
}
