import {useEffect,useState} from 'react';
import {request} from '../lib/live';
import {useTask} from '../lib/workflow';
type Item={case_id:string;incident_id:string;cycle:number;outcome:string;state:string};
export default function OutcomeReviews({token}:{token:string}){
 const [items,setItems]=useState<Item[]>([]),[version,bump]=useState(0),[error,setError]=useState(''),task=useTask();
 useEffect(()=>{let active=true;request<Item[]>('/officer/feedback-reviews',{Authorization:'Bearer '+token}).then(v=>{if(active){setItems(v);setError('');}}).catch(()=>{if(active)setError('State reviewer access required for outcome examples.');});return()=>{active=false;};},[token,version]);
 return <section className="panel p-5"><h2>Reviewed outcome examples</h2><p>Approval saves category, urgency, outcome and routing changes for policy evaluation. Free text, location and reporter identity stay out of the example.</p>{error||(!items.length&&'No feedback awaiting review.')}
 {items.map(v=><article key={v.case_id+v.incident_id+v.cycle}><a href={'#review/'+v.case_id}>{v.case_id}</a> · repair {v.cycle} · {v.outcome} · {v.state} {v.state==='pending'&&['approved','excluded'].map(decision=><button key={decision} disabled={task.busy} onClick={()=>void task.run(async()=>{await request('/officer/feedback-reviews/'+v.case_id+'/'+v.incident_id+'/'+v.cycle,{Authorization:'Bearer '+token},{decision});bump(n=>n+1);})}>{decision==='approved'?'Approve example':'Exclude'}</button>)}</article>)}{task.error&&<p role="alert">{task.error}</p>}</section>;
}
