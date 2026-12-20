import { useEffect, useState } from 'react';
import { request,useRecordRefresh } from '../lib/live';
import { dateTime, errorText, human } from '../lib/workflow';

type AuditEvent = {seq:number; case_id:string; at:number; action:string;previous_status?:string|null;new_status?:string|null;department?:string|null};
type Snapshot = {
  totals:Record<string,number>; schema_version:number; database:string; configuration:Record<string,string>;
  delivery:{whatsapp_jobs:Record<string,number>;department_notices:Record<string,number>;last_whatsapp_inbound:number|null};
  registrations:{reference:string; registered_at:number|null; receipts:number}[]; events:AuditEvent[];
};
type Relationship = {
  intake_photo:{evidence_id:string;mime:string;bytes:number;analysis:string|null;model:string|null;observations:string|null}|null;
  assessment:{category:string|null;urgency:string|null;suggested_department:string|null;fallback:string|null;provider_error_code?:string|null};
  push_events:{audience:string;event:number;state:string;devices:number}[];
  community:{issue:string;contribution:number|null;participant:string|null;kind:string;state:string}[];
  local_notices:{id:number;action:string;seen:number;recipient:string}[];
  complaint:string; citizen:string|null; received:number;
  items:{id:string; incident_id:string; department:string|null; individual_status:string}[];
  feedback:{case_id:string; cycle:number; outcome:string; at:number}[]; history:AuditEvent[];
};

export default function DatabaseOverview({token}:{token:string}) {
  const [version,refresh] = useState(0);
  useRecordRefresh(refresh);
  const [input,setInput] = useState(''),[selected,select] = useState('');
  const [overview,setOverview] = useState<{version:number;data?:Snapshot;error?:string}>();
  const [lookup,setLookup] = useState<{version:number;id:string;data?:Relationship;error?:string}>();
  const snapshot=overview?.version===version?overview.data:undefined;
  const error=overview?.version===version?overview.error:'';
  const result=lookup?.version===version&&lookup.id===selected?lookup:undefined;
  const trace=result?.data, traceError=result?.error;
  useEffect(()=>{
    const controller = new AbortController();
    request<Snapshot>('/state/database',{Authorization:'Bearer '+token},undefined,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setOverview({version,data});})
      .catch(e=>{if(!controller.signal.aborted)setOverview({version,error:errorText(e)});});
    return ()=>controller.abort();
  },[version,token]);
  useEffect(()=>{
    if(!selected)return;
    const controller=new AbortController();
    request<Relationship>('/state/database/receipt?case_id='+encodeURIComponent(selected),
      {Authorization:'Bearer '+token},undefined,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setLookup({version,id:selected,data});})
      .catch(e=>{if(!controller.signal.aborted)setLookup({version,id:selected,error:errorText(e)});});
    return ()=>controller.abort();
  },[selected,token,version]);
  function inspect(id:string){setInput(id);select(id);}
  return <section className="panel p-4 space-y-4">
    <div className="page-title"><h2>Database overview</h2><button className="quiet-btn" onClick={()=>refresh(v=>v+1)}>Refresh records</button></div>
    {error?<p role="alert">{error}</p>:!snapshot?<p role="status">Reading the database…</p>:<>
      <p>{snapshot.database} · SQLite schema {snapshot.schema_version}</p>
      <div className="metric-grid">{Object.entries(snapshot.totals).map(([name,value])=><article key={name}><strong>{value}</strong><span>{human(name)}</span></article>)}</div>
      <p>Complaints count original submissions. A split complaint can have several case-to-incident links.</p>
      <h3>Provider configuration</h3><p>{Object.entries(snapshot.configuration).map(([k,v])=>k+' · '+v).join('  |  ')}</p>
      <details><summary>Channel activity in this workspace</summary>
        <p>Last WhatsApp inbound · {snapshot.delivery.last_whatsapp_inbound?dateTime(snapshot.delivery.last_whatsapp_inbound):'No inbound message recorded'}</p>
        {Object.entries({'WhatsApp jobs':snapshot.delivery.whatsapp_jobs,'Department notices':snapshot.delivery.department_notices}).map(([name,states])=>
          <p key={name}>{name} · {Object.entries(states).map(([state,count])=>human(state)+' '+count).join(' · ')||'No jobs recorded'}</p>)}
      </details>
      <details><summary>Recent registrations</summary>
      {snapshot.registrations.length?<ul>{snapshot.registrations.map(r=><li key={r.reference}><code>{r.reference}</code> · {r.registered_at?dateTime(r.registered_at):'Registration date unavailable'} · {r.receipts} linked receipts</li>)}</ul>:<p>No registered accounts.</p>}
      </details><details><summary>Recent database events ({snapshot.events.length})</summary>{snapshot.events.map(e=><p key={e.seq}>{dateTime(e.at)} · {human(e.action)} · <button className="underline" onClick={()=>inspect(e.case_id)}>{e.case_id}</button></p>)}</details>
    </>}
    <form onSubmit={e=>{e.preventDefault();inspect(input.trim());}}><label>Complaint reference<input className="field" required pattern="TC-[0-9a-f]{32}" placeholder="TC-…" value={input} onChange={e=>setInput(e.target.value)}/></label><button className="primary-link">Trace receipt</button></form>
    {traceError?<p role="alert">{traceError}</p>:selected&&!trace?<p role="status">Loading relationships…</p>:trace&&<section className="space-y-2">
      <h3>Receipt relationships</h3><p>{trace.citizen||'Guest receipt'} → {trace.complaint} · {dateTime(trace.received)}</p>
      {trace.assessment?.category&&<p>Assessment · {[trace.assessment.category,trace.assessment.urgency,trace.assessment.suggested_department,trace.assessment.fallback,trace.assessment.provider_error_code].filter(Boolean).join(' · ')}</p>}
      {trace.intake_photo?.model&&<p>Photo model · {trace.intake_photo.model} · {JSON.parse(trace.intake_photo.observations||'[]').join(', ')}</p>}
      {trace.push_events?.map(e=><p key={e.audience+e.event+e.state}>Device delivery · event {e.event} · {e.audience} · {human(e.state)} · {e.devices} device(s)</p>)}
      {trace.intake_photo&&<p>Private intake photo · {trace.intake_photo.evidence_id} · {trace.intake_photo.bytes} bytes · {trace.intake_photo.analysis||'Analysis pending'}</p>}
      {trace.community?.map(c=><p key={c.contribution||c.issue}>{c.issue} · {c.participant||'Awaiting local observations'} {c.kind} {c.state}</p>)}
      {trace.local_notices?.map(n=><p key={n.id}>Notification {n.id} · {n.recipient} · {human(n.action)} · {n.seen?'Read':'Unread'}</p>)}
      {trace.items.map(i=><p key={i.id}>{i.id} → {i.incident_id} → {i.department||'Awaiting routing'} · {human(i.individual_status)}</p>)}
      <h4>Feedback</h4>{trace.feedback.length?trace.feedback.map(f=><p key={f.case_id+f.cycle+f.at}>{dateTime(f.at)} · {f.case_id} · {f.outcome}</p>):<p>No feedback recorded.</p>}
      <details><summary>Latest case history ({trace.history.length})</summary>{trace.history.map(e=><p key={e.seq}>{dateTime(e.at)} · {human(e.action)} · {e.case_id}
        {e.new_status&&<> · {human(e.previous_status||'new')} → {human(e.new_status)}</>}{e.department&&<> · {e.department}</>}</p>)}</details>
    </section>}
  </section>;
}
