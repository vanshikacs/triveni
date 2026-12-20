import QualityReview from './QualityReview';
import { lazy, Suspense, useEffect, useState } from 'react';
import { Assistance } from './Assistance';
import { Button } from '../components/ui';
import { request } from '../lib/live';
import { EvidenceForm, RecordView } from './CaseHistory';
import { dateTime, human, useTask, useTimelineUpdates, type Detail, type Work } from '../lib/workflow';
import directory from '../../data/department_directory.json';

import { FolderKanban, ListFilter, MapPin, Timer, Users, Search, Wand2, ClipboardCheck } from 'lucide-react';
import { useInterface, words } from '../lib/interface';
const Tactical=lazy(()=>import('./Tactical'));

type Incident = Work & {pending_verification:boolean;department_messages:number;department:string|null;category:string|null;priority:string;area:string|null;district:string|null;location_id:string|null;
  received:number;review_due:number|null;overdue:boolean;cases:string[];summary:string;fallback:string|null};
const names:Record<string,string> = Object.fromEntries(directory.departments.map(d=>[d.id,d.name]));
const labels:Record<string,string>={verify:'Verify intake evidence',reject:'Reject with supervisor reason',accept:'Accept responsibility',assign:'Assign officer',progress:'Record field progress',transfer:'Transfer department',clarify:'Request information',
  resolve:'Submit completed repair',escalate:'Escalate for review',approve_brief:'Approve emergency brief',message:'Send case message',reopen:'Reopen complaint'};
export function IncidentActions({detail,token,reload,mode}:{detail:Detail;token:string;reload:()=>Promise<void>;mode:string}) {
  const {staff,locale}=useInterface();const t=(en:string,hi:string)=>words(locale,en,hi);
  const [action,setAction]=useState(mode==='brief'&&(detail.case.safety.length||detail.case.current?.urgency==='P1')?'approve_brief':mode==='relay'?'message':mode==='orchestrator'?'assign':'accept'),[note,setNote]=useState(''),[assignee,setAssignee]=useState('');
  const [translated,setTranslated]=useState(''),[lang,setLang]=useState('en'),[desk,setDesk]=useState('');
  const [source,setSource]=useState(''),[interpretation,setInterpretation]=useState('');
  const [proof,setProof]=useState(''),[contribution,setContribution]=useState(''),[reason,setReason]=useState('');
  const task=useTask();
  const headers={Authorization:'Bearer '+token},path='/cases/'+detail.case.id;
  const isUrgent=detail.case.safety.length>0||detail.case.current?.urgency==='P1';
  const eligible=directory.departments.filter(d=>d.id!==detail.case.current?.suggested_department&&d.jurisdictions.some(j=>
    (directory.jurisdictions as Record<string,string[]>)[j].includes(detail.case.location_id||'')));
  const actionHindi:Record<string,string>={verify:'साक्ष्य सत्यापित करें',reject:'कारण सहित अस्वीकार करें',accept:'ज़िम्मेदारी स्वीकार करें',assign:'अधिकारी नियुक्त करें',progress:'प्रगति दर्ज करें',transfer:'विभाग बदलें',clarify:'स्पष्टीकरण माँगें',resolve:'मरम्मत पूरी दर्ज करें',escalate:'उच्च अधिकारी को भेजें',approve_brief:'आपात विवरण सत्यापित करें',message:'संदेश भेजें',reopen:'शिकायत फिर खोलें'};
  const selectedDesk=eligible.find(d=>d.id===desk);
  const [category,setCategory]=useState('');
  return <aside className="panel action-panel p-4 space-y-3 self-start">
    <h2 className="pane-heading"><ClipboardCheck size={19}/>{t('Action center','कार्रवाई केंद्र')}</h2><a href={'#review/'+detail.case.id} className="review-link"><Wand2 size={15}/>{t('Correct classification or routing','वर्गीकरण या विभाग सुधारें')}</a><p>{human(detail.work.status)} · {detail.work.assignee||'Unassigned'}</p>
    {action==='escalate'&&<p>Demo escalation authority · {directory.departments.find(d=>d.id===detail.case.current?.suggested_department)?.escalation_authority||'Central human review'}</p>}
    {action==='resolve'&&<p>Selected completion evidence is shared with every linked citizen.</p>}
    {isUrgent&&<p className="text-alarm">Emergency review · contact 112 directly if needed. Staff messages remain internal to this case.</p>}
    <form className="space-y-3" onSubmit={e=>{e.preventDefault();void task.run(async()=>{
      await request('/officer'+path+'/action',headers,{action,revision:detail.work.revision,note,assignee:assignee||null,
        ...(action==='resolve'?{evidence_id:proof}:{}),...(action==='transfer'?{department:desk,category:category||selectedDesk?.issue_categories[0]}:{}),
        ...(translated?{translated,target_language:lang}:{})});setNote('');setTranslated('');await reload();
    });}}>
      <label>{t('Incident action','कार्रवाई चुनें')}<select className="field" value={action} onChange={e=>setAction(e.target.value)}>{Object.entries(labels).filter(([k])=>(isUrgent||k!=='approve_brief')&&(k!=='reopen'||['verified','awaiting_feedback','rejected'].includes(detail.work.status))).map(([k,v])=><option key={k} value={k}>{t(v,actionHindi[k])}</option>)}</select></label>
      {['assign','accept'].includes(action)&&<label>{t('Responsible officer or team','ज़िम्मेदार अधिकारी या टीम')}<input className="field" minLength={2} maxLength={60} required={action==='assign'} value={assignee} onChange={e=>setAssignee(e.target.value)}/></label>}
      {action==='transfer'&&<><label>{t('Receiving department','प्राप्तकर्ता विभाग')}<select className="field" required value={desk} onChange={e=>{setDesk(e.target.value);setCategory('');}}><option value="">Choose eligible desk</option>{eligible.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        {selectedDesk&&<label>Transferred category<select className="field" value={category||selectedDesk.issue_categories[0]} onChange={e=>setCategory(e.target.value)}>{selectedDesk.issue_categories.map(c=><option key={c}>{c}</option>)}</select></label>}</>}
      {action==='resolve'&&<label>{t('Completion evidence','मरम्मत का साक्ष्य')}<select className="field" required value={proof} onChange={e=>setProof(e.target.value)}><option value="">Select saved evidence below</option>{detail.evidence.filter(e=>e.actor!=='citizen'&&!e.cycle).map(e=><option value={e.id} key={e.id}>{e.caption}</option>)}</select></label>}
      <label>{action==='transfer'?t('Reason for transfer','स्थानांतरण का कारण'):t('Action note','कार्रवाई का विवरण')}<textarea className="field" rows={3} required minLength={3} maxLength={800} value={note} onChange={e=>setNote(e.target.value)}/></label>
      <small>{['message','clarify','approve_brief'].includes(action)?'Visible to this case owner.':'Shared repair update for all linked cases.'}</small>
      {['message','clarify','approve_brief'].includes(action)&&<details><summary>Add staff interpretation</summary><label>Target language<select className="field" value={lang} onChange={e=>setLang(e.target.value)}>{['en','hi','awa','bho','hinglish'].map(l=><option key={l}>{l}</option>)}</select></label>
        <label>Translated text<textarea className="field" value={translated} maxLength={800} onChange={e=>setTranslated(e.target.value)}/></label></details>}
      <Button variant="primary" disabled={task.busy}>{t('Save incident action','कार्रवाई सहेजें')}</Button>
    </form>
    <details><summary>Interpret a citizen message</summary><form className="space-y-2" onSubmit={e=>{e.preventDefault();void task.run(async()=>{
      await request('/officer'+path+'/interpret',headers,{source_event:source?Number(source):null,translation:interpretation,target_language:lang});setInterpretation('');await reload();});}}>
      <label>Source message<select className="field" value={source} onChange={e=>setSource(e.target.value)}><option value="">Original complaint</option>{detail.timeline.filter(e=>e.actor==='citizen').map(e=><option key={e.id} value={e.id}>{e.note}</option>)}</select></label>
      <label>Interpretation language<select className="field" value={lang} onChange={e=>setLang(e.target.value)}>{['en','hi','awa','bho','hinglish'].map(l=><option key={l}>{l}</option>)}</select></label>
      <label>Staff interpretation<textarea required maxLength={1000} className="field" value={interpretation} onChange={e=>setInterpretation(e.target.value)}/></label><Button disabled={task.busy}>Save interpretation</Button>
    </form></details>
    <details open={action==='resolve'}><summary>{t('Add field evidence','कार्यस्थल का साक्ष्य जोड़ें')}</summary><EvidenceForm path={path} headers={headers} done={async id=>{setProof(id);await reload();}}/></details>
    {staff?.role==='reviewer'&&detail.work.status==='verified'&&!detail.recognition&&<details><summary>Review Jan Samman contribution</summary><form className="space-y-2" onSubmit={e=>{e.preventDefault();void task.run(async()=>{
      await request('/officer'+path+'/recognition',headers,{evidence_id:contribution,reason});await reload();});}}>
      <label>Useful citizen evidence<select className="field" required value={contribution} onChange={e=>setContribution(e.target.value)}><option value="">Choose evidence</option>{detail.evidence.filter(e=>e.actor==='citizen').map(e=><option value={e.id} key={e.id}>{e.caption}</option>)}</select></label>
      <label>Verification reason<input className="field" required minLength={5} value={reason} onChange={e=>setReason(e.target.value)}/></label><Button disabled={task.busy}>Approve contribution (reviewer)</Button></form></details>}
    {!!detail.feedback.length&&<button className="quiet-btn" onClick={()=>{const feedback=document.getElementById('case-feedback');feedback?.focus();feedback?.scrollIntoView({block:'center'});}}>Review citizen feedback ({detail.feedback.length})</button>}
    {staff?.role==='reviewer'&&!isUrgent&&detail.work.status==='verified'&&<QualityReview key={detail.case.id+detail.work.cycle} cid={detail.case.id} cycle={detail.work.cycle} token={token}/>}
    {detail.recognition&&<p>Verified contribution · {detail.recognition.points} points</p>}{task.error&&<p role="alert">{task.error}</p>}
  </aside>;
}

export default function Department({token,mode,initialCase}:{token:string;mode:string;initialCase?:string}){
  const {locale,staff}=useInterface();const central=staff?.profile==='central_grievance_officer';const t=(en:string,hi:string)=>words(locale,en,hi);const [rows,setRows]=useState<Incident[]>([]),[detail,setDetail]=useState<Detail|null>(null);
  const [q,setQ]=useState(''),[queue,setQueue]=useState(mode==='priority'?'priority':''),[region,setRegion]=useState(''),[department,setDepartment]=useState(''),[area,setArea]=useState('');
  const task=useTask();
  const [now,setNow]=useState(()=>Date.now()/1000);
  const [categoryFilter,setCategoryFilter]=useState(''),[severity,setSeverity]=useState(''),[table,setTable]=useState(false);
  useEffect(()=>{const timer=window.setInterval(()=>setNow(Date.now()/1000),30000);return ()=>window.clearInterval(timer);},[]);
  const fetchDetail=async(id:string,t=token)=>setDetail(await request<Detail>('/cases/'+id+'/timeline',{Authorization:'Bearer '+t}));
  async function load(t=token) {
    const list=await request<Incident[]>('/officer/incidents',{Authorization:'Bearer '+t});setRows(list);
    const accessible=list.flatMap(r=>r.cases),wanted=detail?.case.id||initialCase||'';
    const id=wanted?(accessible.includes(wanted)?wanted:list.find(r=>r.incident_id===wanted)?.cases[0]):(mode==='priority'?list.find(r=>r.priority==='P1'):list[0])?.cases[0];
    if(id) await fetchDetail(id,t);else setDetail(null);
  }
  useEffect(()=>{void task.run(()=>load());},[token,initialCase]); // eslint-disable-line react-hooks/exhaustive-deps
  useTimelineUpdates(detail?.case.id,{Authorization:'Bearer '+token},setDetail);
  useEffect(()=>{let active=true;const update=()=>{void request<Incident[]>('/officer/incidents',{Authorization:'Bearer '+token})
    .then(list=>{if(active)setRows(list);}).catch(()=>{});};
    window.addEventListener('triveni-record-updated',update);
    return()=>{active=false;window.removeEventListener('triveni-record-updated',update);};},[token]);
  const filtered=rows.filter(r=>(!categoryFilter||r.category===categoryFilter)&&(!severity||r.priority===severity)&&(!area||r.location_id===area)&&(!region||r.district===region)&&(!department||r.department===department)&&
    (!queue||r.status===queue||queue==='messages'&&r.department_messages>0||queue==='pending_verification'&&r.pending_verification||queue==='priority'&&r.priority==='P1'||queue==='overdue'&&r.overdue&&!r.first_review||queue==='unassigned'&&!r.assignee||queue==='awaiting_department'&&!r.department)&&
    [r.incident_id,r.summary,r.area,r.department,...r.cases].join(' ').toLowerCase().includes(q.toLowerCase()));
  const selected=filtered.find(r=>r.cases.includes(detail?.case.id||''));
  const titles:Record<string,string>={desk:words(locale,'Department workspace','विभागीय कार्यक्षेत्र'),relay:words(locale,'RELAY communication','RELAY संवाद'),map:words(locale,'Map view','मानचित्र'),priority:words(locale,'Priority incidents','प्राथमिक घटनाएँ'),orchestrator:words(locale,'Response orchestrator','कार्रवाई समन्वय')};
  return <section className="ops desk-page"><div className="page-title"><div><div className="eyeline"><span className="mini-rule"/>OPERATIONS</div><h1>{central&&mode==='desk'?t('Central grievance intake','केंद्रीय शिकायत कक्ष'):titles[mode]}</h1></div>
    <button className="quiet-btn" disabled={task.busy} onClick={()=>void task.run(()=>load())}><FolderKanban size={17}/>{t('Refresh inbox','इनबॉक्स रीफ़्रेश करें')}</button></div>
    {central&&<div className="intake-counts" aria-live="polite"><span>New <strong>{rows.filter(r=>r.status==='new').length}</strong></span><span>Awaiting department <strong>{rows.filter(r=>!r.department).length}</strong></span><span>Pending verification <strong>{rows.filter(r=>r.pending_verification).length}</strong></span></div>}
    <div className="desk-filters"><label><span><Search size={14}/>{t('Search','खोजें')}</span><input className="field" placeholder="Landmark, case or incident" value={q} onChange={e=>setQ(e.target.value)}/></label>
      <label>{t('Queue','कतार')}<select className="field" value={queue} onChange={e=>setQueue(e.target.value)}><option value="">All incidents</option>{['new','awaiting_department','pending_verification','messages','clarification_required','transferred','intake_verified','rejected','unassigned','assigned','acknowledged','priority','overdue','in_progress','escalated','awaiting_feedback','reopened','verified'].map(v=><option value={v} key={v}>{human(v)}</option>)}</select></label>
      <label>{t('District','जिला')}<select className="field" value={region} onChange={e=>setRegion(e.target.value)}><option value="">All districts</option>{[...new Set(rows.map(r=>r.district).filter(Boolean))].map(v=><option key={v}>{v}</option>)}</select></label>
      <label>{t('Jurisdiction','क्षेत्र')}<select className="field" value={area} onChange={e=>setArea(e.target.value)}><option value="">All areas</option>{[...new Map(rows.filter(r=>r.location_id).map(r=>[r.location_id,r.area])).entries()].map(([id,name])=><option value={id!} key={id}>{name}</option>)}</select></label>
      <label>{t('Department','विभाग')}<select className="field" value={department} onChange={e=>setDepartment(e.target.value)}><option value="">All accessible desks</option>{[...new Set(rows.map(r=>r.department).filter(Boolean))].map(v=><option key={v} value={v!}>{names[v!]}</option>)}</select></label>
      </div>
    <Assistance token={token} cid={detail?.case.id} location={detail?.case.location_id}/>
    <details><summary>Category, severity and table view</summary><label>Issue category<select className="field" value={categoryFilter} onChange={e=>setCategoryFilter(e.target.value)}><option value="">All categories</option>{[...new Set(rows.map(r=>r.category).filter(Boolean))].map(c=><option key={c} value={c!}>{c}</option>)}</select></label>
    <label>Severity band<select className="field" value={severity} onChange={e=>setSeverity(e.target.value)}><option value="">All priorities</option>{['P1','P2','P3','P4'].map(p=><option key={p}>{p}</option>)}</select></label>
    <label><input type="checkbox" checked={table} onChange={e=>setTable(e.target.checked)}/> Show incident table</label>
    {table&&<table><thead><tr><th>Priority</th><th>District</th><th>Category</th><th>Status</th></tr></thead><tbody>{filtered.map(r=><tr key={r.cases[0]}><td>{r.priority}</td><td>{r.district}</td><td><button onClick={()=>void task.run(()=>fetchDetail(r.cases[0]))}>{r.category||'Review'}</button></td><td>{human(r.status)}</td></tr>)}</tbody></table>}</details>
    <div className="work-panes">
      <div className="queue-pane panel"><h2 className="pane-heading"><ListFilter size={18}/>{central?t('Incoming complaints','प्राप्त शिकायतें'):t('Priority queue','प्राथमिकता कतार')} <b>{filtered.length}</b></h2>{!filtered.length&&<p>No complaints match these filters.</p>}
      {filtered.map(r=><button disabled={task.busy} data-receipt={r.cases[0]} key={r.cases[0]} className={'queue-card '+(selected===r?'chosen':'')} onClick={()=>void task.run(()=>fetchDetail(r.cases[0]))}>
        <div className="queue-eyebrow"><span className={'status-pill '+(r.priority==='P1'?'critical':'')}>{r.priority}</span><span>{human(r.status)}</span></div><strong>{r.category||'Review needed'}</strong><p className="line-clamp-2">{r.summary}</p>
        <small><MapPin size={13}/>{r.area||'Area unverified'} · <Users size={13}/>{r.cases.length}</small><small><Timer size={13}/>{r.first_review?'Reviewed':r.review_due?(r.review_due<now?'Overdue · ':'Due · ')+dateTime(r.review_due):'No review target'}</small><small>{r.assignee||'Unassigned'}</small></button>)}</div>
      {detail&&selected?<><div className="panel intelligence-pane p-4 space-y-3"><div className="eyeline">INCIDENT INTELLIGENCE</div><h2>{names[selected.department||'']||'Routing review'}</h2>
        <p className="break-all text-sm">{selected.incident_id}</p><p>First desk review · {selected.first_review?dateTime(selected.first_review):selected.review_due?(selected.review_due<now?'Overdue':'Due')+' '+dateTime(selected.review_due)+' ('+Math.ceil(Math.abs(selected.review_due-now)/3600)+'h '+(selected.review_due<now?'past due':'remaining')+')':'SLA unavailable'}</p>
        <label>{t('Linked citizen case','संबंधित शिकायत')}<select className="field" value={detail.case.id} onChange={e=>void task.run(()=>fetchDetail(e.target.value))}>{selected.cases.map(id=><option key={id}>{id}</option>)}</select></label>
        {mode==='map'&&<Suspense fallback={null}><Tactical token={token} cid={detail.case.id} visible={filtered.map(r=>r.incident_id)}/></Suspense>}
        {mode!=='map'&&<a className="review-link" href={'#map/'+detail.case.id}><MapPin size={15}/>View location on map</a>}
        <RecordView key={detail.case.id} detail={detail} headers={{Authorization:'Bearer '+token}}/>
        </div><IncidentActions key={detail.case.id} detail={detail} token={token} mode={mode} reload={load}/></>:<p>Select an incident to inspect its cases.</p>}
    </div>{task.error&&<p role="alert">{task.error}</p>}</section>;
}
