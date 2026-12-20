import { useEffect, useState } from 'react';
import { Button } from '../components/ui';
import { request, type LiveCase } from '../lib/live';
import { useInterface } from '../lib/interface';
import { AuditSearch } from './State';
import directory from '../../data/department_directory.json';
import lgd from '../../data/lgd_up.json';

const categories = [...new Set(directory.departments.flatMap(d => d.issue_categories))].sort();
type Event = {seq:number; at:number; action:string; actor:string; [field:string]:unknown};

export default function CaseQueue({credential,initialCase}:{credential:string;initialCase?:string}) {
  const {staff}=useInterface();
  const [rows,setRows] = useState<LiveCase[]>([]);
  const [active,setActive] = useState('');
  const [loaded,setLoaded] = useState(false);
  const [inbox,setInbox] = useState('');
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const [history,setHistory] = useState<Event[]>([]);
  const [category,setCategory] = useState('other');
  const [urgency,setUrgency] = useState('P3');
  const [place,setPlace] = useState('');
  const [desk,setDesk] = useState('');
  const [incident,setIncident] = useState('');
  const [reason,setReason] = useState('');
  const [checked,setChecked] = useState(false);
  const [reviewRevision,setReviewRevision]=useState(-1);
  const current = rows.find(r => r.id === active);
  const visible = rows.filter(r => !inbox || r.current?.suggested_department===inbox);
  const headers = {Authorization:'Bearer '+credential};
  const options = directory.departments.filter(d => d.issue_categories.includes(category) && d.jurisdictions.some(
    j => (directory.jurisdictions as Record<string,string[]>)[j].includes(place)));
  async function action(fn:()=>Promise<void>) {
    setBusy(true); setError('');
    try { await fn(); } catch(e) { setError(e instanceof Error ? e.message : 'Request failed.'); } finally { setBusy(false); }
  }
  async function select(row: LiveCase) {
    setReviewRevision(row.revision);
    setActive(row.id); setCategory(row.current?.category || 'other');
    setUrgency(row.current?.urgency || (row.safety.length ? 'P1':'P3'));
    setPlace(row.location_id || ''); setDesk(row.current?.suggested_department || '');
    setIncident(row.incident_id); setReason(''); setChecked(false); setHistory([]);
    setHistory(await request<Event[]>('/officer/cases/'+row.id+'/audit',headers));
  }
  async function load(selected=active) {
    const list = await request<LiveCase[]>('/officer/cases',headers);
    setLoaded(true); setRows(list);
    const filtered = list.filter(r => !inbox || r.current?.suggested_department===inbox);
    const row = filtered.find(r=>r.id===selected) || filtered[0]; if(row) await select(row); else setActive('');
  }
  useEffect(()=>{void action(()=>load(initialCase));},[credential,initialCase]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(()=>{
    if(busy)return;
    const controller=new AbortController();
    let pending=false;
    const update=async()=>{
      if(pending||document.visibilityState!=='visible')return;
      pending=true;
      try{
        const data=await request<LiveCase[]>('/officer/cases',{Authorization:'Bearer '+credential},undefined,controller.signal);
        if(!controller.signal.aborted)setRows(data);
      }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Queue refresh failed.');}
      finally{pending=false;}
    };
    const timer=window.setInterval(update,20000);
    window.addEventListener('focus',update);
    window.addEventListener('triveni-record-updated',update);
    return ()=>{controller.abort();window.clearInterval(timer);window.removeEventListener('focus',update);window.removeEventListener('triveni-record-updated',update);};
  },[credential,busy]);
  return <section className="citizen-page ops space-y-4">
    <div className="page-title"><div><div className="eyeline">CASE REVIEW</div><h1>Citizen complaints</h1></div>
    <Button disabled={busy} onClick={()=>void action(()=>load())}>Refresh queue</Button></div>
    <a href="#desk" className="underline mr-4">Open department workspace</a><a href="#walkthroughCommand" className="underline text-sm">Open fictional incident walkthrough</a>
    {error && <p role="alert">{error}</p>}
    {loaded && <label className="block">Department inbox<select className="field" value={inbox} disabled={busy} onChange={e=>{
      const id=e.target.value; setInbox(id); const row=rows.find(r=>!id || r.current?.suggested_department===id);
      if(row) void action(()=>select(row)); else setActive('');
    }}><option value="">All cases for review</option>{directory.departments.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>}
    {loaded && !visible.length && <p>The queue is empty.</p>}
    {loaded&&!current&&visible.length>0&&<Button onClick={()=>void action(()=>select(visible[0]))}>Open next complaint</Button>}
    {current && <fieldset disabled={busy} className="panel p-5 space-y-4">
      <label className="block">Case<select className="field" value={active} onChange={e=>{const r=rows.find(x=>x.id===e.target.value);if(r) void action(()=>select(r));}}>
        {visible.map(r=><option key={r.id} value={r.id}>{r.current?.urgency || (r.safety.length?'P1':'Pending')} · {r.id} · {r.stage}</option>)}
      </select></label>
      <blockquote className="border-l-2 border-indigo pl-3">{current.text}</blockquote>
      {current.location_label && <p>Reported location · {current.location_label}</p>}
      <p>Original recommendation · {current.original ? [current.original.category,current.original.urgency,current.original.suggested_department || 'abstain'].join(' · ') : 'Awaiting analysis'}</p>
      {current.current?.evidence?.map((q,i)=><p key={i} className="text-sm">Report evidence · {q}</p>)}
      {current.run_info?.fallback && <p>Limited fallback · {current.run_info.fallback.replaceAll('_',' ')}</p>}
      {current.current?.uncertainty?.length ? <p>Review flags · {current.current.uncertainty.join(', ')}</p> : null}
      {['received','processing','fallback_review'].includes(current.stage) && <Button onClick={()=>void action(async()=>{
        await request('/cases/'+active+'/process',headers,{}); await load();
      })}>Retry analysis</Button>}
      <form className="space-y-3" onSubmit={e=>{e.preventDefault();void action(async()=>{
        await request('/officer/cases/'+active+'/decision',headers,{revision:reviewRevision,category,urgency,department:desk || null,
          location_id:place || null,incident_id:incident.startsWith('TI-')?incident:null,link_action:incident==='reject'?'reject':incident==='separate'?'separate':'review',reason,danger_reassessed:checked}); await load();
      });}}>
        <div className="grid sm:grid-cols-2 gap-3">
          <label>Category<select className="field" value={category} onChange={e=>{setCategory(e.target.value);setDesk('');}}>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
          <label>Urgency<select className="field" value={urgency} onChange={e=>setUrgency(e.target.value)}>{['P1','P2','P3','P4'].map(v=><option key={v}>{v}</option>)}</select></label>
          <label>Verified area<select className="field" value={place} onChange={e=>{setPlace(e.target.value);setDesk('');}}>
            <option value="">Unknown</option>{lgd.entities.map(p=><option key={p.id} value={p.id}>{p.name} · {p.kind}</option>)}</select></label>
          <label>Department<select className="field" value={desk} onChange={e=>setDesk(e.target.value)}><option value="">Abstain / await clarification</option>
            {options.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        </div>
        {current.candidates?.map(c=><p key={c.incident_id}>Proposed link · {c.incident_id} · {c.shared_features.join(', ')} · {c.evidence_ref}</p>)}
        <label className="block">Incident relationship<select className="field" value={incident} onChange={e=>setIncident(e.target.value)}>
          <option value="reject">Reject proposed association · retain current incident</option>
          <option value="separate">Unlink this case into a new incident</option>
          {[...new Set(['TI-'+active.slice(3),...rows.map(r=>r.incident_id)])].map(id=><option key={id} value={id}>{id}{id==='TI-'+active.slice(3)?' · original incident':''}</option>)}
        </select></label>
        <label className="block">Reason for decision<input className="field" minLength={5} maxLength={240} required value={reason} onChange={e=>setReason(e.target.value)}/></label>
        {(current.safety.length>0 || current.current?.urgency==='P1') && urgency!=='P1' && <label className="block"><input type="checkbox" required checked={checked} onChange={e=>setChecked(e.target.checked)}/> I reassessed the reported immediate danger.</label>}
        {current.revision!==reviewRevision&&<p role="alert">This case changed during review. Refresh the queue to review its latest revision.</p>}
        <Button type="submit" variant="primary" disabled={current.revision!==reviewRevision}>Save reviewed decision</Button>
      </form>
      <div className="decision-steps"><span>Original assessment</span><span>{current.stage==='reviewed'?'Officer verified':'Officer review pending'}</span><span>{history.some(e=>e.action==='example_approved')?'Example approved':'Example approval pending'}</span></div>
      <details><summary>Decision audit history ({history.length})</summary><ol className="space-y-2 mt-2">{history.map(e=><li key={e.seq}>
        <strong>{e.action}</strong> · {new Date(e.at*1000).toLocaleString()} · {e.actor}
        <pre className="text-xs whitespace-pre-wrap break-words">{JSON.stringify(Object.fromEntries(Object.entries(e).filter(([k])=>!['seq','at','action','actor'].includes(k))),null,2)}</pre>
      </li>)}</ol></details>
      {staff?.role==='reviewer'&&current.stage==='reviewed' && <Button onClick={()=>void action(async()=>{
        const last=history.filter(e=>e.action==='officer_decision').at(-1);
        if(last) await request('/officer/cases/'+active+'/approve-example/'+last.seq,headers,{}); await load();
      })}>Approve routing example (reviewer)</Button>}
    </fieldset>}
    {loaded&&<AuditSearch token={credential}/>}
  </section>;
}
