import { useEffect, useState } from 'react';
import { request } from '../lib/live';
import { useTask } from '../lib/workflow';
import { useInterface, words } from '../lib/interface';
import { Button } from '../components/ui';
import directory from '../../data/department_directory.json';
import {Communications} from './Communications';
import ResponseServices from './ResponseServices';

type Invite={requirement?:{state:string;due:number|null};id:string;case_id:string;department:string;reason:string;state:string;can_respond:boolean};
export function Assistance({cid,token,location}:{cid?:string;token:string;location?:string|null}){
  const [required,setRequired]=useState(false);
  const [rows,setRows]=useState<Invite[]>([]),[desk,setDesk]=useState(''),[reason,setReason]=useState(''),[joined,setJoined]=useState('');
  const {locale,staff}=useInterface(),t=(a:string,b:string)=>words(locale,a,b),task=useTask(),h={Authorization:'Bearer '+token};
  const load=async()=>setRows(await request('/officer/assistance',h));
  useEffect(()=>{void task.run(load);},[token,cid]); // eslint-disable-line react-hooks/exhaustive-deps
  const desks=directory.departments.filter(d=>d.jurisdictions.some(j=>(directory.jurisdictions as Record<string,string[]>)[j].includes(location||'')));
  return <details className="panel p-4"><summary>{t('Supporting departments and handovers','सहायक विभाग और हस्तांतरण')}</summary>
    <button onClick={()=>void task.run(load)}>{t('Refresh requests','अनुरोध रीफ़्रेश करें')}</button>
    <label>{t('Coordination note','समन्वय का कारण')}<input className="field" maxLength={300} value={reason} onChange={e=>setReason(e.target.value)}/></label>
    {cid&&<><label><input type="checkbox" checked={required} onChange={e=>setRequired(e.target.checked)}/> Required work before closure</label><select className="field" aria-label="Supporting department" value={desk} onChange={e=>setDesk(e.target.value)}><option value="">—</option>{desks.map(d=><option value={d.id} key={d.id}>{d.name}</option>)}</select>
    <Button disabled={task.busy||!desk||reason.trim().length<5} onClick={()=>void task.run(async()=>{await request('/officer/cases/'+cid+'/assistance',h,{department:desk,reason,required});await load();})}>{t('Request internal assistance','आंतरिक सहायता माँगें')}</Button></>}
    {rows.filter(r=>!cid||r.case_id===cid||r.can_respond).map(r=><div key={r.id} className="service-card"><b>{r.department} · {r.state}</b><p>{r.reason}</p>
    {r.requirement&&<p>Required work · {r.requirement.state}</p>}{r.requirement?.state==='open'&&((r.can_respond&&r.state==='acknowledged')||staff?.role==='reviewer')&&<Button disabled={reason.trim().length<6} onClick={()=>void task.run(async()=>{await request('/officer/assistance/'+r.id+'/finish',h,{exception:staff?.role==='reviewer',reason});await load();})}>{staff?.role==='reviewer'?'Record exception':'Complete supporting work'}</Button>}
    {r.can_respond&&r.state==='requested' &&['acknowledged','declined'].map(state=><Button key={state} disabled={task.busy||reason.trim().length<4} onClick={()=>void task.run(async()=>{await request('/officer/assistance/'+r.id,h,{state,reason});await load();})}>{state==='acknowledged'?t('Acknowledge','स्वीकार करें'):t('Decline','अस्वीकार करें')}</Button>)}
    {r.can_respond&&r.state==='acknowledged'&&<Button onClick={()=>setJoined(r.case_id)}>{t('Open responder consultation','उत्तरदाता संवाद खोलें')}</Button>}</div>)}
    {joined&&<><Communications key={joined} cid={joined} headers={h} supporting/><ResponseServices key={joined+'-response'} cid={joined} token={token}/></>} {task.error&&<p role="alert">{task.error}</p>}</details>;
}
