import { useState } from 'react';
import { MapPin, Map, ExternalLink } from 'lucide-react';
import type { Detail } from '../lib/workflow';
import lgd from '../../data/lgd_up.json';
export default function IncidentMap({detail}:{detail:Detail}){
  const [open,setOpen]=useState(false);
  const match=detail.location.match(/GPS\s+(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)/);
  const coords=match&&Math.abs(Number(match[1]))<=90&&Math.abs(Number(match[2]))<=180?[Number(match[1]),Number(match[2])]:null;
  const area=lgd.entities.find(p=>p.id===detail.case.location_id)?.name;
  const box=coords?[coords[1]-.018,coords[0]-.012,coords[1]+.018,coords[0]+.012]:[77.0,23.85,84.65,30.45];
  const params=new URLSearchParams({bbox:box.join(','),layer:'mapnik'});if(coords)params.set('marker',coords.join(','));
  const url=coords?'https://www.openstreetmap.org/?mlat='+coords[0]+'&mlon='+coords[1]+'#map=15/'+coords.join('/'):'https://www.openstreetmap.org/#map=7/26.8/80.9';
  return <section className="location-card"><h3><Map size={18}/> Tactical map</h3>
    <p><MapPin size={14}/> {area||'Jurisdiction unverified'}</p><p>{detail.location||'No landmark supplied.'}</p>
    <small>{coords?'Citizen-shared GPS · '+coords.join(', '):'Uttar Pradesh overview. This case has no shared GPS position.'}</small>
    {open?<><iframe title="OpenStreetMap incident area" referrerPolicy="no-referrer" loading="lazy" src={'https://www.openstreetmap.org/export/embed.html?'+params}/><p>If map tiles are unavailable, use the location above.</p><a href={url} target="_blank" rel="noreferrer">Open external map <ExternalLink size={14}/></a></>:<button className="quiet-btn" onClick={()=>setOpen(true)}>Load OpenStreetMap</button>}
  </section>;
}
