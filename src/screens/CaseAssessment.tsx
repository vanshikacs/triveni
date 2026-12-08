import { useEffect, useState } from 'react';
import { headersFor,pathFor,request,type Ticket } from '../lib/live';
import { human,type Detail } from '../lib/workflow';
export function Assessment({detail}:{detail:Detail}){
  const c=detail.credibility;if(!c)return null;
  return <section className="assessment-block"><h3>Incident assessment</h3>
    <p>Human verification · {human(c.verification)}. Classification confidence · uncalibrated.</p>
    <p>Reported people affected · {c.reported_people??'Unknown'} · Linked receipts · {c.independent_receipts} · Similar incidents awaiting review · {c.similar_candidates}</p>
    <p>Available information · {Object.entries(c.coverage).filter(([,v])=>v).map(([k])=>human(k)).join(', ')||'Pending'}</p>
    <p>Reported hazards or injuries · {[...c.safety_reasons.map(human),...c.observations.injury_observations].join(' · ')||'None identified in the report'}</p></section>;
}
export function ReceiptAssessment({ticket,revision}:{ticket:Ticket;revision:number}){
  const [detail,setDetail]=useState<Detail|null>(null),[error,setError]=useState('');
  useEffect(()=>{let alive=true;request<Detail>(pathFor(ticket)+'/timeline',headersFor(ticket)).then(d=>{if(alive){setDetail(d);setError('');}}).catch(()=>{if(alive)setError('Assessment unavailable. Your receipt can be reopened in Track complaints.');});return()=>{alive=false;};},[ticket.request_id,ticket.token,revision]);
  return detail?<Assessment detail={detail}/>:<p>{error}</p>;
}
