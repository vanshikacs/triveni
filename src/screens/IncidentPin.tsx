import {lazy,Suspense,useState} from 'react';
const MapCanvas=lazy(()=>import('./VeraMap'));
export default function IncidentPin({onApply}:{onApply:(s:string)=>void}){
 const [open,setOpen]=useState(false),[latitude,setLat]=useState(''),[longitude,setLon]=useState('');
 const valid=latitude.trim()!==''&&longitude.trim()!==''&&Number.isFinite(+latitude)&&Number.isFinite(+longitude)&&Math.abs(+latitude)<=85&&Math.abs(+longitude)<=180;
 return <details onToggle={e=>setOpen(e.currentTarget.open)} className="mt-2"><summary>Place an incident pin</summary><p>Enter coordinates or select the incident site on the map.</p>
 {open&&<Suspense fallback={<p>Loading map controls…</p>}><MapCanvas ownerView rows={valid?[{incident_id:'Draft pin',category:'Incident location',priority:'',pin:{lat:+latitude,lon:+longitude,accuracy_m:null}}]:[]} selected="Draft pin" onPick={()=>{}} onLocationPick={(lat,lon)=>{setLat(lat.toFixed(5));setLon(lon.toFixed(5));}}/></Suspense>}
    <label>Incident latitude<input className="field" inputMode="decimal" value={latitude} onChange={e=>setLat(e.target.value)}/></label>
    <label>Incident longitude<input className="field" inputMode="decimal" value={longitude} onChange={e=>setLon(e.target.value)}/></label>
    <button className="quiet-btn" type="button" disabled={!valid} onClick={()=>{onApply('GPS '+Number(latitude).toFixed(5)+', '+Number(longitude).toFixed(5)+' (citizen-selected pin)');}}>Use this incident pin</button></details>;
}
