import { lazy, Suspense, useEffect, useState } from 'react';
import { LockKeyhole } from 'lucide-react';
import { useStore } from './lib/store';
import { useConfirm, useToast } from './components/ui';
import { PortalShell, restrictedRoutes, stateOnly } from './components/PortalShell';
import { InterfaceContext, words, type Locale, type Staff } from './lib/interface';
import { request } from './lib/live';
import { CitizenHome, Profile } from './screens/Citizen';
import { isSection } from './lib/vera';
const Performance=lazy(()=>import('./screens/Performance'));
const JanSamman=lazy(()=>import('./screens/JanSamman'));
const Help=lazy(()=>import('./screens/Support')), Locations=lazy(()=>import('./screens/Locations'));
import './screens/experience.css';
const CitizenMessages=lazy(()=>import('./screens/Communications'));
const VeraWorkspace=lazy(()=>import('./screens/VeraWorkspace')), JanVaani=lazy(()=>import('./screens/JanVaani')), Oversight=lazy(()=>import('./screens/Oversight'));
const Jury=lazy(()=>import('./screens/Jury')), Impact=lazy(()=>import('./screens/Impact'));

const Report=lazy(()=>import('./screens/Report')), Department=lazy(()=>import('./screens/Department')), CaseQueue=lazy(()=>import('./screens/CaseQueue'));
const State=lazy(()=>import('./screens/State')), CaseHistory=lazy(()=>import('./screens/CaseHistory')), Tools=lazy(()=>import('./screens/WorkspaceViews'));
const Intelligence=lazy(()=>import('./screens/Intelligence')), Command=lazy(()=>import('./screens/Command')), Samples=lazy(()=>import('./screens/SampleCases')), Entry=lazy(()=>import('./screens/Entry'));

export function toHash(path:string){const parts=path.split('/').filter(Boolean);return parts.length?'#'+parts.join('-'):'#home';}
export function navigate(path:string){window.location.hash=toHash(path);}
function readRoute(){
  const raw=window.location.hash.replace(/^#\/?/,'')||'home';
  if(raw.includes('/'))return raw.split('/');
  const split=raw.indexOf('-');return split<0?[raw]:[raw.slice(0,split),raw.slice(split+1)];
}
function SignIn({route,enter,locale}:{route:string;enter:(s:Staff)=>void;locale:Locale}){
  const [token,setToken]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const t=(en:string,hi:string)=>words(locale,en,hi);
  const label=route==='state'?'State reviewer access token':route==='command'||route==='review'?'Staff access token':'Department or staff access token';
  return <div className="citizen-page"><article className="signin-panel"><span className="service-icon"><LockKeyhole/></span><div className="eyeline">{t('STAFF ACCESS','कर्मचारी प्रवेश')}</div><h1>{t('Workspace sign in','कार्यक्षेत्र में प्रवेश')}</h1><p>{t('Use your staff credential to open the workspace assigned to your role.','अपने कार्यक्षेत्र के लिए कर्मचारी टोकन दर्ज करें।')}</p>
    <form onSubmit={async e=>{e.preventDefault();setError('');setBusy(true);try{
      const data=await request<Staff>('/staff/login',{Authorization:'Bearer '+token},{});
      if(stateOnly.has(route)&&data.role!=='reviewer')throw new Error('State reviewer access is required for analytics.');
      enter(data);
    }catch(err){setError(err instanceof Error?err.message:'Sign-in unavailable.');}finally{setBusy(false);}}}>
    <label>{t(label,'कर्मचारी प्रवेश टोकन')}<input className="field" type="password" autoComplete="off" required value={token} onChange={e=>setToken(e.target.value)}/></label>
    <button className="primary-link" disabled={busy}>{busy?t('Verifying…','जाँच जारी…'):route==='command'?t('Open queue','कतार खोलें'):t('Open workspace','कार्यक्षेत्र खोलें')}</button>{error&&<p role="alert">{error}</p>}</form></article></div>;
}
export default function App(){
  const [[seg,param,incident],setRoute]=useState(readRoute);const [staff,setStaff]=useState<Staff|null>(null);
  const [locale,setLanguage]=useState<Locale>(()=>localStorage.getItem('triveni-interface-language')==='hi'?'hi':'en');
  const {reset}=useStore(),toast=useToast(),{ask,node}=useConfirm();
  function setLocale(v:Locale){localStorage.setItem('triveni-interface-language',v);setLanguage(v);}
  useEffect(()=>{document.documentElement.lang=locale;},[locale]);
  useEffect(()=>{document.documentElement.dataset.large=String(localStorage.getItem('triveni-large_text')==='true');document.documentElement.dataset.motion=String(localStorage.getItem('triveni-reduce_motion')==='true');document.documentElement.dataset.theme=localStorage.getItem('triveni-theme')||'light';},[]);
  useEffect(()=>{const on=()=>{setRoute(readRoute());window.scrollTo(0,0);};window.addEventListener('hashchange',on);return()=>window.removeEventListener('hashchange',on);},[]);
  const legacy=seg==='walkthroughReport'||seg==='walkthroughCommand'||seg==='intelligence'||seg==='walkthrough'||(seg==='command'&&param?.startsWith('INC-'));
  const restricted=!legacy&&(restrictedRoutes.has(seg)||seg==='review');
  const logout=()=>{if(staff)void request('/staff/logout',{Authorization:'Bearer '+staff.token},{}).catch(()=>{});setStaff(null);};
  let screen;
  if(restricted&&!staff)screen=<SignIn key={seg} route={seg} enter={setStaff} locale={locale}/>;
  else if(stateOnly.has(seg)&&staff?.role!=='reviewer')screen=<section className="citizen-page"><h1>State reviewer access required</h1><a href="#desk">Open department workspace</a></section>;
  else if(seg==='vera'||seg==='exercise')screen=<VeraWorkspace view={param||'overview'} chosen={incident} demo/>;
  else if(['messages','updates','rooms','relay'].includes(seg))screen=<CitizenMessages chosen={param} room={seg==='rooms'||seg==='relay'||incident==='room'}/>;
  else if(staff&&isSection(seg))screen=<VeraWorkspace view={seg} chosen={param} demo={false}/>;
  else if(seg==='desk'||seg==='fieldmap'||seg==='priority'||seg==='orchestrator'||seg==='relay'||seg==='map')screen=<Department key={seg+'/'+(param||'')} mode={seg==='fieldmap'?'map':seg} initialCase={param} token={staff!.token}/>;
  else if(seg==='janvaani')screen=<JanVaani/>;
  else if(seg==='performance')screen=<section className="citizen-page"><h1>Department performance</h1><Performance/></section>;
  else if(seg==='inspections'||seg==='evaluation')screen=<Oversight view={seg} token={staff!.token}/>;
  else if(seg==='state')screen=<State token={staff!.token}/>;
  else if(seg==='review'||(seg==='command'&&!legacy))screen=<CaseQueue key={param} initialCase={param} credential={staff!.token}/>;
  else if(restricted)screen=<Tools key={seg} view={seg} staff={staff!}/>;
  else if(seg==='history')screen=<CaseHistory key={param} chosen={param}/>;
  else if(seg==='samman')screen=<JanSamman section={param}/>;
  else if(seg==='locations')screen=<Locations chosen={param}/>;
  else if(seg==='jury')screen=<Jury/>;
  else if(seg==='help')screen=<Help/>;
  else if(seg==='impact')screen=<Impact/>;
  else if(seg==='profile')screen=<Profile/>;
  else if(seg==='report'||seg==='walkthroughReport')screen=<Report key={seg} mode={param} walkthrough={seg==='walkthroughReport'}/>;
  else if(seg==='intelligence')screen=<Intelligence complaintId={param}/>;
  else if(seg==='walkthroughCommand'||legacy&&seg==='command')screen=<Command incidentId={param}/>;
  else if(seg==='samples')screen=<Samples/>;
  else if(seg==='walkthrough')screen=<Entry/>;
  else screen=<CitizenHome/>;
  const demoReset=legacy?<button onClick={()=>ask({title:'Reset the demo?',body:<p>Restore the fictional walkthrough in this browser.</p>,confirm:'Reset demo',tone:'danger',onConfirm:()=>{reset();navigate('/');toast({tone:'success',text:'Demo reset. Simulated data restored.'});}})}>Reset demo</button>:null;
  return <InterfaceContext.Provider value={{locale,setLocale,staff}}><PortalShell key={staff?.identity||'public'} segment={seg} onLogout={logout} reset={demoReset}>
    <Suspense fallback={<p className="citizen-page" role="status">Loading workspace…</p>}>{screen}</Suspense></PortalShell>{node}</InterfaceContext.Provider>;
}
