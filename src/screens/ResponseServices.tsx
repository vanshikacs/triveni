import {lazy,Suspense,useEffect,useState} from 'react';
import {request} from '../lib/live';
import {dateTime,human,useTask} from '../lib/workflow';
import {departmentName} from '../lib/vera';
type Desk={department:string;state:string;next:string|null;history:{state:string;at:number;note:string}[]};
const RouteMap=lazy(()=>import('./VeraMap'));
type Road={road_m:number;travel_seconds:number;line:[number,number][];as_of:number;source:string};
type Response={routing_configured:boolean;resources:{name:string;kind:string;source:string;straight_line_m:number|null;route:string|null}[];departments:Desk[];responders:{actor:string;expires:number}[]};
export default function ResponseServices({cid,token}:{cid:string;token:string}){
 const [road,setRoad]=useState<(Road&{name:string})|null>(null);
 const [data,setData]=useState<Response|null>(null),[note,setNote]=useState(''),[version,bump]=useState(0),[error,setError]=useState(''),task=useTask();
 useEffect(()=>{setRoad(null);setData(null);let active=true;const load=()=>request<Response>('/officer/cases/'+cid+'/response',{Authorization:'Bearer '+token}).then(d=>{if(active){setData(d);setError('');}}).catch(()=>{if(active)setError('Response resources unavailable.');});void load();const timer=setInterval(load,20000);return()=>{active=false;clearInterval(timer);};},[cid,token,version]);
 return <section className="v-panel"><h3>Response resources and actions</h3>{error&&<p role="alert">{error}</p>}{data&&<>
 {data.resources.length?data.resources.map(r=><p key={r.source+r.name}><strong>{r.kind} · {r.name}</strong> · {r.straight_line_m===null?'Distance unknown':(r.straight_line_m/1000).toFixed(2)+' km straight line'} · <a href={r.source} target="_blank" rel="noreferrer">Directory source</a> {data.routing_configured&&<button disabled={task.busy} onClick={()=>void task.run(async()=>{setRoad(null);const path=await request<Road>('/officer/cases/'+cid+'/assistance/road-route',{Authorization:'Bearer '+token},{name:r.name,source:r.source});setRoad({...path,name:r.name});})}>Share route endpoints with configured provider</button>} {r.route&&<a href={r.route} target="_blank" rel="noreferrer">Open configured route</a>}</p>):<p>No current verified facilities in the available directory for this area.</p>}
 {road&&<div className="v-inset"><strong>{road.name} to incident</strong><p>{(road.road_m/1000).toFixed(2)} km by road · Estimated drive {Math.ceil(road.travel_seconds/60)} min · {road.source} · {dateTime(road.as_of)}</p><Suspense fallback={<p>Loading route…</p>}><RouteMap rows={[]} selected="" token={token} caseId={cid} onPick={()=>{}} roadLine={road.line}/></Suspense></div>}
 {data.responders.filter(r=>r.expires>Date.now()/1000).map(r=><p key={r.actor}>Shared responder position · {r.actor} · expires {dateTime(r.expires)}</p>)}
 {data.departments.map(d=><article key={d.department} className="v-inset"><strong>{departmentName(d.department)}</strong><p>{human(d.state)}</p>{d.history.map((h,i)=><small key={i}>{dateTime(h.at)} · {human(h.state)} · {h.note}<br/></small>)}{d.next&&<form onSubmit={e=>{e.preventDefault();void task.run(async()=>{await request('/officer/cases/'+cid+'/assistance/response',{Authorization:'Bearer '+token},{state:d.next,note});setNote('');bump(n=>n+1);});}}><label>Officer observation<input className="field" required minLength={5} maxLength={300} value={note} onChange={e=>setNote(e.target.value)}/></label><button disabled={task.busy}>Record {human(d.next)}</button></form>}</article>)}</>}
 {task.error&&<p role="alert">{task.error}</p>}</section>;
}
