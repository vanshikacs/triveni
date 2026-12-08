import {useEffect,useRef,useState} from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {request} from '../lib/live';
import {useTask} from '../lib/workflow';
import {Button} from '../components/ui';
type Pin={id:string;lat:number;lon:number;case_id:string;priority:string;accuracy_m:number|null};
type Overlay={points:Pin[];without_pin:number;responders:{actor:string;lat:number;lon:number;expires:number}[];resources:{name:string;source:string;lat:number;lon:number;kind:string}[];
  satellite:string|null;attribution:string;route:string|null};
export default function Tactical({token,cid,visible}:{token:string;cid:string;visible:string[]}){
  const ref=useRef<HTMLDivElement>(null),[data,setData]=useState<Overlay|null>(null),[opened,setOpen]=useState(false),[sat,setSat]=useState(false);
  const [notice,setNotice]=useState(''),task=useTask(),headers={Authorization:'Bearer '+token},filter=visible.join(',');
  useEffect(()=>{let active=true;async function load(){try{const result=await request<Overlay>('/officer/tactical',{Authorization:'Bearer '+token});if(active)setData(result);}catch{if(active){setData(null);setNotice('Tactical data unavailable.');}}}void load();const timer=setInterval(load,20000);return()=>{active=false;clearInterval(timer);};},[token]);
  useEffect(()=>{if(!opened||!data||!ref.current)return;
    const map=L.map(ref.current,{scrollWheelZoom:false}).setView([26.85,80.95],7);
    const satellite=sat&&data.satellite?.startsWith('https://')&&data.attribution;
    L.tileLayer(satellite?data.satellite!:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:satellite?'Satellite imagery':'© OpenStreetMap contributors'}).addTo(map);
    const pins=data.points.filter(p=>filter.split(',').includes(p.id)), layer=L.layerGroup().addTo(map);
    function draw(){layer.clearLayers();const cells=new Map<string,Pin[]>();for(const p of pins){const xy=map.project([p.lat,p.lon]),k=Math.floor(xy.x/45)+','+Math.floor(xy.y/45);cells.set(k,[...(cells.get(k)||[]),p]);}
      for(const group of cells.values()){const p=group[0],pos:L.LatLngTuple=[p.lat,p.lon];const label=document.createElement('span');label.textContent=group.length>1?group.length+' incidents':p.priority+' · '+p.id;
        L.circleMarker(pos,{radius:group.length>1?14:8,color:group.some(x=>x.priority==='P1')?'#9d162e':'#344e6b',fillOpacity:.8}).bindTooltip(label).addTo(layer);
        if(group.length===1&&p.accuracy_m)L.circle(pos,{radius:p.accuracy_m,weight:1,fillOpacity:.1}).bindTooltip('Reported location accuracy').addTo(layer);}
      for(const p of data!.responders.filter(p=>p.expires>Date.now()/1000)){const tag=document.createElement('span');tag.textContent='Shared responder position · '+p.actor;L.circleMarker([p.lat,p.lon],{color:'#21805a',radius:6}).bindTooltip(tag).addTo(layer);}
      for(const p of data!.resources){const label=document.createElement('span');label.textContent=p.kind+' · '+p.name;L.circleMarker([p.lat,p.lon],{color:'#6460a4',radius:6}).bindTooltip(label).addTo(layer);}}
    if(pins.length)map.fitBounds(L.latLngBounds(pins.map(p=>[p.lat,p.lon])),{maxZoom:15,padding:[20,20]});
    draw();map.on('zoomend',draw);return()=>{map.remove();};
  },[opened,data,sat,filter]);
  const share=()=>new Promise<GeolocationPosition>((ok,no)=>navigator.geolocation?navigator.geolocation.getCurrentPosition(ok,no,{timeout:8000}):no(Error('GPS unavailable.')));
  async function position(enabled:boolean){const gps=enabled?(await share()).coords:null;await request('/officer/cases/'+cid+'/position',headers,gps?{lat:gps.latitude,lon:gps.longitude,accuracy_m:gps.accuracy}:null);setNotice(enabled?'Position shared with authorized incident staff for five minutes.':'Position sharing withdrawn.');}
  return <section className="panel p-4 space-y-2"><h3>Incident and resource overlays</h3>{data&&<><p>{data.without_pin} accessible incidents have no reported pin. {data.resources.length} verified resources available.</p>
    {opened?<><div ref={ref} style={{height:300,zIndex:0}} aria-label="Authorized incident map"/><a href="https://www.openstreetmap.org/copyright">OpenStreetMap attribution</a>
    {data.satellite?.startsWith('https://')&&data.attribution&&<label><input type="checkbox" checked={sat} onChange={e=>setSat(e.target.checked)}/> Satellite · {data.attribution}</label>}</>:<Button onClick={()=>setOpen(true)}>Show scoped map layers</Button>}
    {data.resources.map(r=><p key={r.name+r.lat}><a href={r.source} rel="noreferrer" target="_blank">{r.name} · {r.kind}</a></p>)}
    {data.route?.startsWith('https://')&&data.points.some(p=>p.case_id===cid)&&<a href={data.route.replace('{lat}',String(data.points.find(p=>p.case_id===cid)!.lat)).replace('{lon}',String(data.points.find(p=>p.case_id===cid)!.lon))} target="_blank" rel="noreferrer">Open configured route to incident</a>}</>}
    <div><Button disabled={task.busy} onClick={()=>void task.run(()=>position(true))}>Share my current position for 5 minutes</Button> <Button disabled={task.busy} onClick={()=>void task.run(()=>position(false))}>Withdraw position</Button></div>
    <p role="status">{task.error||notice}</p></section>;
}
