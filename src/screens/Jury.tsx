import { workspaceSession } from '../lib/workspace';
import { useEffect,useState } from 'react';
import { request } from '../lib/live';
import { human,useTask } from '../lib/workflow';
import { useInterface,words } from '../lib/interface';
import { Button } from '../components/ui';
const routes=[
 ['splitting','One report, three department tickets','एक रिपोर्ट, तीन विभाग',['Submit road, water and lighting faults','Assign the water ticket independently']],
 ['inspection','Quarterly inspection and prevention','तिमाही निरीक्षण',['Record two separate leaks','Assign a quarterly inspection','Record findings and preventive work']],
 ['channels','Telephone and WhatsApp intake','फोन और व्हाट्सऐप',['Describe a fault by telephone','Confirm the case and hear the ID','Check status through the keypad']],
 ['civic','Multilingual grievance and repair','बहुभाषी शिकायत और मरम्मत',['Submit Hindi report','Assign repair crew','Record progress','Submit completion evidence','Confirm repair']],
 ['pipeline','Twelve reports, one pipeline','बारह शिकायतें, एक पाइप',['Review 12 related reports and a separate library pipe','Assign one repair owner','Record field progress']],
 ['emergency','Accident and responder handover','दुर्घटना और उत्तरदाता हस्तांतरण',['Report accident','Open RELAY and add an observation','Request medical review','Acknowledge as the medical desk','Record handover']],
 ['correction','Correct a routing decision','विभाग का निर्णय सुधारें',['Report streetlight failure','Introduce a fictional routing error','Correct the desk after field review','Approve reviewed example']],
 ['recognition','Bhojpuri report to verified repair','भोजपुरी शिकायत से सत्यापित मरम्मत तक',['Review and register the Bhojpuri report','Acknowledge and clarify in Messages','Record the field update','Submit field proof','Confirm the repair','Review the contribution and inspect recurrence']]
] as const;
type View={area?:string;quality?:number|null;reviewed?:number;minimum?:number;recurring?:number;peer_groups?:number;correspondence?:string[];performance?:Record<string,{verified:number;incidents:number;ratings_received:number;demo_quality_score:number|null}>;scenario:string;step:number;total:number;cases:number;incidents:number;case_id?:string;incident_id?:string;events:string[];messages?:string[];status?:string;owner?:string;department?:string;linked?:number[];recognition?:{points:number};original?:{category:string;suggested_department:string|null};assessment?:{category:string;urgency:string;summary:string}};
export default function Jury(){
  const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);const task=useTask();
  const [key,setKey]=useState(()=>workspaceSession.getItem('triveni-jury')||''),[v,setV]=useState<View|null>(null);
  const h={'X-Jury-Token':key};const selected=routes.find(r=>r[0]===v?.scenario);
  useEffect(()=>{if(key)void task.run(async()=>setV(await request('/jury/session',{'X-Jury-Token':key})));},[key]); // eslint-disable-line react-hooks/exhaustive-deps
  async function start(s:string){const result=await request<View&{token:string}>('/jury/start',{},{scenario:s});workspaceSession.setItem('triveni-jury',result.token);setV(result);setKey(result.token);}
  return <section className="citizen-page ops"><h1>{t('Explore TRIVENI AI — Jury Demonstration','त्रिवेणी एआई का जूरी प्रदर्शन')}</h1><a className="quiet-btn" href="#exercise/overview">Explore the fictional department workspace →</a>
    <p>{t('Fictional records in a private sandbox. Each step runs an internal case action.','निजी अभ्यास क्षेत्र में काल्पनिक रिकॉर्ड। हर चरण एक आंतरिक कार्रवाई चलाता है।')}</p>
    {(['localhost','127.0.0.1'].includes(location.hostname)&&['8000','5173'].includes(location.port))&&<a className="primary-link" href="http://localhost:5174/#samman">Open populated jury workspace</a>}
    {!v?<div className="quick-grid">{routes.map(r=><button className="service-card" key={r[0]} disabled={task.busy} onClick={()=>void task.run(()=>start(r[0]))}>{t(r[1],r[2])}</button>)}</div>:
    <article className="service-card space-y-3"><h2>{selected&&t(selected[1],selected[2])}</h2><p>{v.step} / {v.total}</p>
      <p>{v.cases} {t('complaints','शिकायतें')} · {v.incidents} {t('incidents','घटनाएँ')}</p>
      {v.case_id&&<><p className="break-all">{v.case_id}<br/>{v.incident_id}</p><p>{v.assessment?.summary}</p>{v.area&&<p>Reported service area · {v.area}</p>}<p>{v.assessment?.urgency} · {v.department} · {v.status} · {v.owner}</p>
      <p>{t('Reports per incident','प्रति घटना रिपोर्ट')} · {v.linked?.join(' / ')}</p>{v.messages?.map((m,i)=><p key={i}>{m}</p>)}{v.recognition&&<p>Jan Samman · {v.recognition.points} demo points</p>}
      {v.correspondence?.length?<section><h3>Case conversation</h3>{v.correspondence.map((m,i)=><p key={i}>{m}</p>)}</section>:null}
      {v.scenario==='recognition'&&v.step===v.total&&<section><h3>Drishti · exercise outcomes</h3>{Object.entries(v.performance||{}).map(([desk,p])=><p key={desk}>{desk} · {p.verified}/{p.incidents} verified · {p.ratings_received} citizen ratings</p>)}<p>Jan Samman · {v.quality??'Awaiting review'}/100 across {v.reviewed} reviewed incident(s). A citizen rank requires {v.minimum}.</p><p>Quarterly inspection candidates · {v.recurring}. Published department groups · {v.peer_groups}. Each group needs at least five incidents.</p></section>}
      {v.scenario==='splitting'&&<p>{v.messages?.join(' · ')}</p>}
      {v.scenario==='channels'&&<p>{v.messages?.at(-1)}</p>}
      {v.original&&<p>Original recommendation · {v.original.category} · {v.original.suggested_department||'Review'}<br/>Current decision · {v.assessment?.category} · {v.department||'Review'}</p>}
      <details><summary>{t('Decision history','निर्णय इतिहास')}</summary><ol>{v.events.map((e,i)=><li key={i}>{human(e)}</li>)}</ol></details></>}
      {v.step<v.total&&<Button disabled={task.busy} onClick={()=>void task.run(async()=>setV(await request('/jury/advance',h,{step:v.step})))}>{selected?.[3][v.step]}</Button>}
      <Button disabled={task.busy} onClick={()=>void task.run(async()=>{await request('/jury/reset',h,{});workspaceSession.removeItem('triveni-jury');setV(null);setKey('');})}>{t('Reset my fictional exercise','अपना काल्पनिक अभ्यास रीसेट करें')}</Button></article>}
    {task.error&&<p role="alert">{task.error}</p>} <a href="#walkthrough">{t('Open the fictional browser walkthrough','काल्पनिक ब्राउज़र प्रदर्शन खोलें')}</a></section>;
}
