import { useState } from 'react';

type Point={lat:number;lon:number};
const start={lat:26.85,lon:80.95};
function pixels(p:Point,z:number){
  const scale=256*2**z, s=Math.sin(Math.max(-85,Math.min(85,p.lat))*Math.PI/180);
  return {x:(p.lon+180)/360*scale,y:(.5-Math.log((1+s)/(1-s))/(4*Math.PI))*scale};
}
function point(x:number,y:number,z:number):Point{
  const scale=256*2**z;
  return {lon:((x/scale*360)%360+360)%360-180,lat:Math.atan(Math.sinh(Math.PI*(1-2*y/scale)))*180/Math.PI};
}
export default function IncidentPin({onApply}:{onApply:(s:string)=>void}){
  const [open,setOpen]=useState(false),[center,setCenter]=useState(start),[zoom,setZoom]=useState(7);
  const [latitude,setLat]=useState(''),[longitude,setLon]=useState('');
  const px=pixels(center,zoom);
  const valid=latitude.trim()!==''&&longitude.trim()!==''&&Number.isFinite(+latitude)&&Number.isFinite(+longitude)&&Math.abs(+latitude)<=85&&Math.abs(+longitude)<=180;
  const extent=2**zoom,tiles=[];
  for(let y=Math.floor(px.y/256)-1;y<=Math.floor(px.y/256)+1;y++)for(let x=Math.floor(px.x/256)-1;x<=Math.floor(px.x/256)+1;x++){
    if(y<0||y>=extent)continue;
    tiles.push(<img key={zoom+'/'+x+'/'+y} alt="" draggable={false} width={256} height={256}
      style={{position:'absolute',maxWidth:'none',left:'calc(50% + '+(256*x-px.x)+'px)',top:'calc(50% + '+(256*y-px.y)+'px)'}}
      src={'https://tile.openstreetmap.org/'+zoom+'/'+((x%extent+extent)%extent)+'/'+y+'.png'}/>);
  }
  return <details className="mt-2"><summary>Place an incident pin</summary><p>Enter coordinates or select the incident site on the map.</p>
    {!open?<button type="button" className="quiet-btn" onClick={()=>setOpen(true)}>Load OpenStreetMap tiles</button>:<>
      <div style={{height:220,maxWidth:420,position:'relative',overflow:'hidden',background:'#dedbd0',cursor:'crosshair'}} onClick={e=>{
        const r=e.currentTarget.getBoundingClientRect(),p=point(px.x+e.clientX-r.left-r.width/2,px.y+e.clientY-r.top-r.height/2,zoom);
        setLat(p.lat.toFixed(5));setLon(p.lon.toFixed(5));setCenter(p);
      }}>{tiles}<span aria-hidden style={{position:'absolute',left:'50%',top:'50%',transform:'translate(-50%,-50%)',color:'#800020',fontSize:28}}>⊕</span></div>
      <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>
      <div><button type="button" className="quiet-btn" disabled={zoom<=5} onClick={()=>setZoom(z=>z-1)}>Zoom out</button> <button type="button" className="quiet-btn" disabled={zoom>=18} onClick={()=>setZoom(z=>z+1)}>Zoom in</button></div></>}
    <label>Incident latitude<input className="field" inputMode="decimal" value={latitude} onChange={e=>setLat(e.target.value)}/></label>
    <label>Incident longitude<input className="field" inputMode="decimal" value={longitude} onChange={e=>setLon(e.target.value)}/></label>
    <button className="quiet-btn" type="button" disabled={!valid} onClick={()=>{setCenter({lat:+latitude,lon:+longitude});onApply('GPS '+Number(latitude).toFixed(5)+', '+Number(longitude).toFixed(5)+' (citizen-selected pin)');}}>Use this incident pin</button></details>;
}
