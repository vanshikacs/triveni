import { useEffect,useState } from 'react';
import { api,request } from '../lib/live';
import { useTask } from '../lib/workflow';
import { Button } from '../components/ui';
import { useInterface,words } from '../lib/interface';

type Stats={incidents:number;cases:number;resolved:number;linked_cases_above_one:number;resolution_hours_median:number|null;resolution_hours_mean:number|null;
  categories:Record<string,number>;months:Record<string,{incidents:number;emergencies:number}>;geographic_coverage:Record<string,number>;
  recurrence:{area:string;category:string;incidents:number}[];forecast:{weekly_mean:number;weekly_sd:number;weeks:number[]}|null;
  register:{incident_id:string;cases:string[];category:string;department:string;status:string;area:string}[]};
export default function Drishti({token}:{token:string}){
  const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);
  const [filters,setFilters]=useState({start:'',end:'',region:'',desk:'',category:'',status:''}),[applied,setApplied]=useState('');
  const [data,setData]=useState<Stats|null>(null);const task=useTask(),h={Authorization:'Bearer '+token};
  const [plan,setPlan]=useState<{recommendations:string[];source:string}|null>(null);
  async function load(){const qs=new URLSearchParams(Object.entries(filters).filter(x=>x[1])).toString();
    const result=await request<Stats>('/officer/insights?'+qs,h);setData(result);setApplied(qs);setPlan(null);}
  useEffect(()=>{void task.run(load);},[token]); // eslint-disable-line react-hooks/exhaustive-deps
  async function download(){const response=await fetch(api+'/officer/reports.csv?'+applied,{headers:h,cache:'no-store',signal:AbortSignal.timeout(30000)});
    if(!response.ok||!response.headers.get('content-type')?.includes('text/csv'))throw Error('Report export unavailable.');
    const href=URL.createObjectURL(await response.blob());const a=document.createElement('a');a.href=href;a.download='triveni-incidents.csv';a.click();setTimeout(()=>URL.revokeObjectURL(href),1000);}
  return <section className="panel p-4 space-y-3"><h2>{t('Drishti · incident intelligence','दृष्टि · घटना विश्लेषण')}</h2>
    <form className="desk-filters" onSubmit={e=>{e.preventDefault();void task.run(load);}}>{Object.entries(filters).map(([key,v],i)=><label key={key}>{t(['From','Through','District','Desk ID','Category','Status'][i],['से','तक','ज़िला','विभाग कोड','श्रेणी','स्थिति'][i])}<input className="field" type={i<2?'date':'text'} value={v} onChange={e=>setFilters({...filters,[key]:e.target.value})}/></label>)}<Button disabled={task.busy}>{t('Apply filters','फ़िल्टर लागू करें')}</Button></form>
    {data&&<><div className="metric-grid">{[[t('Incidents','घटनाएँ'),data.incidents],[t('Resolved','समाधान'),data.resolved],[t('Linked additional reports','संबद्ध अतिरिक्त रिपोर्ट'),data.linked_cases_above_one],
      [t('Median resolution hours','समाधान के मध्यक घंटे'),data.resolution_hours_median??'—']].map(([k,v])=><article key={k}><strong>{v}</strong><span>{k}</span></article>)}</div>
    <p>{t('Mean resolution hours','औसत समाधान घंटे')} · {data.resolution_hours_mean??'—'}</p>
    <p>{Object.entries(data.categories).map(([k,v])=>k+' '+v).join(' · ')}</p><p>{Object.entries(data.geographic_coverage).map(([k,v])=>k+' '+v).join(' · ')}</p>
    {Object.entries(data.months).map(([m,v])=><p key={m}>{m} · {v.incidents} {t('incidents','घटनाएँ')} · {v.emergencies} P1</p>)}
    {data.recurrence.map(r=><p key={r.area+r.category}>{t('Maintenance review','रखरखाव समीक्षा')} · {r.area} · {r.category} · {r.incidents}</p>)}
    <p>{data.forecast?t('Eight-week mean demand','आठ सप्ताह की औसत माँग')+' '+data.forecast.weekly_mean+' ± '+data.forecast.weekly_sd:
      t('More weekly history is needed for a demand forecast.','माँग के अनुमान के लिए अधिक साप्ताहिक इतिहास चाहिए।')}</p>
    <Button disabled={task.busy} onClick={()=>void task.run(download)}>{t('Export filtered CSV','फ़िल्टर की गई CSV डाउनलोड करें')}</Button>
    <Button disabled={task.busy} onClick={()=>void task.run(async()=>setPlan(await request('/officer/planning?'+applied,h,{})))}>Prepare planning brief</Button>
    {plan&&<section><p>Source · {plan.source}</p>{plan.recommendations.length?plan.recommendations.map(r=><p key={r}>{r}</p>):<p>No recurring or overdue incidents in this selection.</p>}</section>}
    <details><summary>{t('Open underlying incidents','संबंधित घटनाएँ खोलें')} ({data.register.length})</summary>{data.register.map(r=><a className="report-row" href={'#desk/'+r.cases[0]} key={r.incident_id}>{r.category} · {r.area||'—'} · {r.status}</a>)}</details></>}
    {task.error&&<p role="alert">{task.error}</p>}</section>;
}
