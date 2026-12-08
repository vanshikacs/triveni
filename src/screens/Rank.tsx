import {useEffect,useState} from 'react';
import {request} from '../lib/live';
import {dateTime,human} from '../lib/workflow';
type Rank={rank:number|null;eligible:number};
type Profile={points:number;contributions:number;verified_reports:number;resolved_incidents:number;history:{case_id:string;points:number;kind:string;at:number}[];state:Rank;districts:Record<string,Rank>;policy:Record<string,number>;badges:string[]};
export default function RecognitionRank({token,version,compact=false}:{token:string;version?:string;compact?:boolean}){
 const [attempt,bump]=useState(0);
 const [data,setData]=useState<Profile|null>(null),[error,setError]=useState('');
 useEffect(()=>{let active=true;request<Profile>('/citizen/contributions',{Authorization:'Bearer '+token}).then(d=>{if(active){setData(d);setError('');}}).catch(()=>{if(active)setError('Private standings unavailable.');});return()=>{active=false;};},[token,version,attempt]);
 return <section className="service-card"><h3>My Jan Samman</h3>{error?<p role="alert">{error} <button onClick={()=>bump(v=>v+1)}>Retry</button></p>:data?<><p>{data.points} recognition points · {data.verified_reports} verified reports · {data.contributions} verified contributions · {data.resolved_incidents} incidents helped resolve</p><p>State rank · {data.state.rank??'Awaiting eligibility'} · {data.state.eligible} eligible participants</p>{Object.entries(data.districts).map(([d,r])=><p key={d}>{d} rank · {r.rank} of {r.eligible}</p>)}{!Object.keys(data.districts).length&&<p>District rank awaits a qualifying contribution in a verified area.</p>}<p>Badges · {data.badges.join(', ')||'None yet'}</p>{compact?<a href="#samman">View contribution history</a>:<details><summary>Contribution history ({data.history.length})</summary><p>{Object.entries(data.policy).map(([kind,points])=>human(kind)+' · '+points+' points').join(' / ')}</p>{data.history.map(h=><p key={h.case_id+h.kind}>{dateTime(h.at)} · {h.case_id} · {human(h.kind)} · +{h.points}</p>)}</details>}</>:<p>Loading private standings…</p>}</section>;
}
