import {useState} from 'react';
import {request} from '../lib/live';
import {useInterface} from '../lib/interface';
import {useTask} from '../lib/workflow';
import {type Facts} from '../lib/vera';
import directory from '../../data/department_directory.json';
export default function ReviewedSplit({token,facts,refresh}:{token:string;facts:Facts;refresh:()=>void}){
 const {staff}=useInterface(),task=useTask();
 const blank={quote:'',department:'',category:''},[faults,setFaults]=useState([{...blank},{...blank}]),[reason,setReason]=useState('');
 if(staff?.role!=='reviewer')return null;
 const desks=directory.departments.filter(d=>d.jurisdictions.some(j=>(directory.jurisdictions as Record<string,string[]>)[j].includes(facts.case.location_id||'')));
 function update(i:number,patch:Partial<typeof blank>){setFaults(items=>items.map((item,n)=>i===n?{...item,...patch}:item));}
 return <details><summary>Review a missed civic ticket split</summary><p>Select independent faults from the original receipt.</p><blockquote>{facts.original_text}</blockquote><form onSubmit={e=>{e.preventDefault();void task.run(async()=>{await request('/officer/cases/'+facts.case.id+'/reviewed-split',{Authorization:'Bearer '+token},{faults,reason});refresh();});}}>
 {faults.map((f,i)=><fieldset key={i}><legend>Issue {i+1}</legend><label>Original excerpt<textarea className="field" required minLength={4} value={f.quote} onChange={e=>update(i,{quote:e.target.value})}/></label>
 <label>Eligible routing<select required className="field" value={f.category+'/'+f.department} onChange={e=>{const [category,department]=e.target.value.split('/');update(i,{category,department});}}><option value="/">Choose a department</option>{desks.flatMap(d=>d.issue_categories.filter(c=>['road','water','streetlight','power','sanitation','school','anganwadi','municipal'].includes(c)).map(c=><option key={c+d.id} value={c+'/'+d.id}>{c} · {d.name}</option>))}</select></label></fieldset>)}
 {faults.length<6&&<button type="button" onClick={()=>setFaults([...faults,{...blank}])}>Add issue</button>}<label>Review reason<input required minLength={5} className="field" value={reason} onChange={e=>setReason(e.target.value)}/></label><button disabled={task.busy}>Create reviewed tickets</button>{task.error&&<p role="alert">{task.error}</p>}</form></details>;
}
