import {useEffect,useState} from 'react';
import MapCanvas from './VeraMap';
import 'leaflet/dist/leaflet.css';
import {request} from '../lib/live';
import {useTask} from '../lib/workflow';
import {Button} from '../components/ui';
type Pin={id:string;lat:number;lon:number;case_id:string;priority:string;accuracy_m:number|null};
type Overlay={points:Pin[];without_pin:number;responders:{actor:string;lat:number;lon:number;expires:number}[];resources:{name:string;source:string;lat:number;lon:number;kind:string}[];
  satellite:string|null;attribution:string;route:string|null};
export default function Tactical({token,cid,visible}:{token:string;cid:string;visible:string[]}){
  const [data,setData]=useState<Overlay|null>(null);
  const [notice,setNotice]=useState(''),task=useTask(),headers={Authorization:'Bearer '+token};
  useEffect(()=>{let active=true;async function load(){try{const result=await request<Overlay>('/officer/tactical',{Authorization:'Bearer '+token});if(active)setData(result);}catch{if(active){setData(null);setNotice('Tactical data unavailable.');}}}void load();const timer=setInterval(load,20000);return()=>{active=false;clearInterval(timer);};},[token]);
  const share=()=>new Promise<GeolocationPosition>((ok,no)=>navigator.geolocation?navigator.geolocation.getCurrentPosition(ok,no,{timeout:8000}):no(Error('GPS unavailable.')));
  async function position(enabled:boolean){const gps=enabled?(await share()).coords:null;await request('/officer/cases/'+cid+'/position',headers,gps?{lat:gps.latitude,lon:gps.longitude,accuracy_m:gps.accuracy}:null);setNotice(enabled?'Position shared with authorized incident staff for five minutes.':'Position sharing withdrawn.');}
  return <section className="panel p-4 space-y-2"><h3>Incident and resource overlays</h3>{data&&<><p>{data.without_pin} accessible incidents have no reported pin. {data.resources.length} verified resources available.</p>
    <MapCanvas token={token} caseId={cid} selected={data.points.find(p=>p.case_id===cid)?.id||''} rows={data.points.filter(p=>visible.includes(p.id)).map(p=>({incident_id:p.id,pin:p,category:'Incident',priority:p.priority}))} onPick={id=>location.hash='#map/'+id}/>
    {data.resources.map(r=><p key={r.name+r.lat}><a href={r.source} rel="noreferrer" target="_blank">{r.name} · {r.kind}</a></p>)}
    {data.route?.startsWith('https://')&&data.points.some(p=>p.case_id===cid)&&<a href={data.route.replace('{lat}',String(data.points.find(p=>p.case_id===cid)!.lat)).replace('{lon}',String(data.points.find(p=>p.case_id===cid)!.lon))} target="_blank" rel="noreferrer">Open configured route to incident</a>}</>}
    <div><Button disabled={task.busy} onClick={()=>void task.run(()=>position(true))}>Share my current position for 5 minutes</Button> <Button disabled={task.busy} onClick={()=>void task.run(()=>position(false))}>Withdraw position</Button></div>
    <p role="status">{task.error||notice}</p></section>;
}
