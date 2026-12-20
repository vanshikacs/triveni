import { mountPath, openPresentationDesk, workspaceSession } from './lib/workspace';
import { lazy, Suspense, useEffect, useState } from 'react';
import { LockKeyhole } from 'lucide-react';
import { useStore } from './lib/store';
import { useConfirm, useToast } from './components/ui';
import { PortalShell, restrictedRoutes, stateOnly } from './components/PortalShell';
import { InterfaceContext, words, type Locale, type Staff } from './lib/interface';
import { pathFor, remember, request, startNewIntake, type Ticket } from './lib/live';
import { CitizenHome, Profile } from './screens/Citizen';
import JuryCases, { type FeaturedCase } from './components/JuryCases';
import { isSection } from './lib/vera';
const Geography=lazy(()=>import('./screens/Geography'));
const Performance=lazy(()=>import('./screens/Performance'));
const JanSamman=lazy(()=>import('./screens/JanSamman'));
const Help=lazy(()=>import('./screens/Support')), Locations=lazy(()=>import('./screens/Locations'));
import './screens/experience.css';
import './screens/recognition.css';
const CitizenMessages=lazy(()=>import('./screens/Communications'));
const VeraWorkspace=lazy(()=>import('./screens/VeraWorkspace')), Oversight=lazy(()=>import('./screens/Oversight'));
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
type WorkspaceKind = 'checking' | 'demo' | 'staff' | 'presentation' | 'unavailable';
function demoSession(role:string){
  return request<Staff>('/showcase/enter/'+encodeURIComponent(role),{},{});
}
function SignIn({route,enter,locale,workspace,presentationAvailable,scene}:{route:string;enter:(s:Staff)=>void;locale:Locale;workspace:WorkspaceKind;presentationAvailable:boolean;scene?:FeaturedCase}){
  const [token,setToken]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const t=(en:string,hi:string)=>words(locale,en,hi);
  const label=route==='state'?'State reviewer access token':route==='command'||route==='review'?'Staff access token':'Department or staff access token';
  const demo=workspace==='demo';
  const offersPin=presentationAvailable && workspace==='staff' && !mountPath && !stateOnly.has(route);
  async function submit(e:React.FormEvent){
    e.preventDefault();
    if(busy || workspace==='checking' || workspace==='unavailable')return;
    setError('');setBusy(true);
    try{
      if(offersPin && /^\d{5}$/.test(token.trim())){
        await openPresentationDesk(token.trim());
        return;
      }
      const data=demo ? await demoSession(scene?'case-'+scene.slug:'supervisor') : await request<Staff>('/staff/login',{Authorization:'Bearer '+token.trim()},{});
      if(stateOnly.has(route)&&data.role!=='reviewer')throw new Error('State reviewer access is required for analytics.');
      enter(data);
    }catch(err){setError(err instanceof Error?err.message:'Sign-in unavailable.');}finally{setBusy(false);}
  }
  return <div className="citizen-page"><article className="signin-panel">
    <span className="service-icon"><LockKeyhole/></span><div className="eyeline">{t('STAFF ACCESS','कर्मचारी प्रवेश')}</div>
    <h1>{demo?t('Demo staff sign in','डेमो कर्मचारी प्रवेश'):t('Workspace sign in','कार्यक्षेत्र में प्रवेश')}</h1>
    {workspace==='checking' ? <p role="status">{t('Connecting to the workspace…','कार्यक्षेत्र से जुड़ रहे हैं…')}</p>
      : workspace==='unavailable' ? <><p role="alert">{t('The workspace could not be reached.','कार्यक्षेत्र से संपर्क नहीं हो सका।')}</p><button className="primary-link" onClick={()=>location.reload()}>{t('Retry connection','फिर कोशिश करें')}</button></>
      : <form onSubmit={submit}>
        <p>{offersPin?t('Use your staff token for this workspace, or enter your demo PIN to open the protected central grievance queue.','इस कार्यक्षेत्र के लिए कर्मचारी टोकन दर्ज करें या सुरक्षित केंद्रीय शिकायत कतार खोलने के लिए अपना डेमो पिन दर्ज करें।'):workspace==='presentation'&&!stateOnly.has(route)?t('Enter your presenter-issued PIN to open the central grievance queue.','केंद्रीय शिकायत कतार खोलने के लिए अपना प्रस्तुति पिन दर्ज करें।'):demo?(scene?t('Enter the assigned exercise department to review this case.','यह मामला देखने के लिए संबंधित अभ्यास विभाग खोलें।'):t('Enter as the exercise supervisor to explore fictional incidents.','काल्पनिक घटनाएँ देखने के लिए अभ्यास पर्यवेक्षक के रूप में प्रवेश करें।')):t('Paste the staff access token issued for this workspace.','इस कार्यक्षेत्र के लिए जारी कर्मचारी टोकन पेस्ट करें।')}</p>
        {offersPin&&<p><a href="/presentation/#desk">{t('Open protected officer PIN sign-in','सुरक्षित अधिकारी पिन प्रवेश खोलें')}</a></p>}
        {!demo&&<label>{offersPin||workspace==='presentation'&&!stateOnly.has(route)?t('Demo officer PIN or staff token','डेमो अधिकारी पिन या कर्मचारी टोकन'):t(label,'कर्मचारी प्रवेश टोकन')}<input className="field" type="password" autoComplete="off" required value={token} onChange={e=>setToken(e.target.value)}/></label>}
        <button className="primary-link" disabled={busy}>{busy?t('Verifying…','जाँच जारी…'):demo?t('Open demo staff dashboard','डेमो कर्मचारी डैशबोर्ड खोलें'):route==='command'?t('Open queue','कतार खोलें'):t('Open workspace','कार्यक्षेत्र खोलें')}</button>
        {error&&<p role="alert">{error}</p>}
      </form>}
  </article></div>;
}
export default function App(){
  const [[seg,param,incident],setRoute]=useState(readRoute);const [staff,setStaff]=useState<Staff|null>(()=>{try{return JSON.parse(workspaceSession.getItem('triveni-staff-session')||'null');}catch{return null;}});
  useLiveUpdates(staff?.token);
  useEffect(()=>{if(!staff){workspaceSession.removeItem('triveni-staff-session');return;}
    workspaceSession.setItem('triveni-staff-session',JSON.stringify(staff));
    const expire=()=>setStaff(null);window.addEventListener('triveni-staff-expired',expire);
    return()=>window.removeEventListener('triveni-staff-expired',expire);
  },[staff]);
  const [locale,setLanguage]=useState<Locale>(()=>localStorage.getItem('triveni-interface-language')==='hi'?'hi':'en');
  const {reset}=useStore(),toast=useToast(),{ask,node}=useConfirm();
  function setLocale(v:Locale){localStorage.setItem('triveni-interface-language',v);setLanguage(v);}
  useEffect(()=>{document.documentElement.lang=locale;},[locale]);
  useEffect(()=>{document.documentElement.dataset.large=String(localStorage.getItem('triveni-large_text')==='true');document.documentElement.dataset.motion=String(localStorage.getItem('triveni-reduce_motion')==='true');document.documentElement.dataset.theme=localStorage.getItem('triveni-theme')||'light';},[]);
  useEffect(()=>{const on=(event:HashChangeEvent)=>{
    const route=readRoute();
    if(route[0]==='report'&&!/^#\/?report(?:[/-]|$)/.test(new URL(event.oldURL).hash))startNewIntake();
    setRoute(route);window.scrollTo(0,0);
  };window.addEventListener('hashchange',on);return()=>window.removeEventListener('hashchange',on);},[]);
  type Scenes={active:Ticket;multi:Ticket;historical_quarter:string;featured?:FeaturedCase[]};
  const [showcase,setShowcase]=useState<Scenes|null>(null),[exerciseError,setExerciseError]=useState('');
  const [juryAvailable,setJuryAvailable]=useState(false);
  const [revision,setRevision]=useState('');
  const [presentationAvailable,setPresentationAvailable]=useState(false);
  const [workspace,setWorkspace]=useState<WorkspaceKind>('checking');
  const [enteringDesk,setEnteringDesk]=useState(false);
  useEffect(()=>{let active=true;
    request<{fictional_workspace?:boolean;jury_available?:boolean;presentation_available?:boolean;presentation_tenant?:boolean}>('/health',{}).then(h=>{
      if(!active)return;
      setJuryAvailable(!!h.jury_available);
      setPresentationAvailable(!!h.presentation_available);
      if(h.presentation_tenant)void request<{commit:string}>('/release',{}).then(r=>{if(active)setRevision(r.commit.slice(0,8));}).catch(()=>{});
      setWorkspace(h.presentation_tenant?'presentation':h.fictional_workspace?'demo':'staff');
      if(h.fictional_workspace)void request<Scenes&{token:string}>('/showcase/enter/citizen',{},{}).then(s=>{
        if(active){
          if(!workspaceSession.getItem('triveni-personal-account')){
            workspaceSession.setItem('triveni-citizen-session',s.token);remember(s.multi);remember(s.active);s.featured?.forEach(remember);
            window.dispatchEvent(new Event('triveni-account'));
          }
          setShowcase(s);
        }
      }).catch(()=>{if(active)setExerciseError('Jury cases could not be loaded. Reload to retry.');});
    }).catch(()=>{if(active)setWorkspace('unavailable');});return()=>{active=false;};
  },[]);
  async function demoRole(role:'water'|'medical'|'supervisor'|'officer'|'water-reviewer'){
    try{setExerciseError('');const session=await demoSession(role);logout();setStaff(session);
      location.hash=role==='water'?'#desk/'+pathFor(showcase!.active).slice(7):role==='medical'?'#desk':role==='supervisor'?'#analytics':'#review';}
    catch{setExerciseError('Exercise sign-in unavailable. Reload to retry.');}
  }
  const legacy=seg==='walkthroughReport'||seg==='walkthroughCommand'||seg==='intelligence'||seg==='walkthrough'||(seg==='command'&&param?.startsWith('INC-'));
  const restricted=!legacy&&(restrictedRoutes.has(seg)||seg==='review');
  const logout=()=>{if(staff)void request('/staff/logout',{Authorization:'Bearer '+staff.token},{}).catch(()=>{});setStaff(null);};
  const featured=showcase?.featured || [];
  const selectedScene=featured.find(scene=>pathFor(scene)==='/cases/'+param);
  async function openDesk(scene:FeaturedCase){
    setEnteringDesk(true);setExerciseError('');
    try{
      const session=await demoSession('case-'+scene.slug);
      logout();setStaff(session);
      location.hash='#desk/'+pathFor(scene).slice(7);
    }catch(err){setExerciseError(err instanceof Error?err.message:'Exercise sign-in unavailable.');}
    finally{setEnteringDesk(false);}
  }
  function openReceipt(scene:FeaturedCase){
    remember(scene);logout();location.hash='#history/'+pathFor(scene).slice(7);
  }
  let screen;
  if(workspace==='demo'&&!showcase&&!exerciseError)screen=<p role="status" className="citizen-page">Opening jury workspace…</p>;
  else if(restricted&&!staff)screen=<SignIn key={seg} route={seg} enter={setStaff} locale={locale} workspace={workspace} presentationAvailable={presentationAvailable} scene={seg==='desk'?selectedScene:undefined}/>;
  else if(stateOnly.has(seg)&&staff?.role!=='reviewer')screen=<section className="citizen-page"><h1>State reviewer access required</h1><a href="#desk">Open department workspace</a></section>;
  else if(seg==='vera'||seg==='exercise')screen=<VeraWorkspace view={param||'overview'} chosen={incident} demo/>;
  else if(['messages','updates','rooms','relay'].includes(seg))screen=<CitizenMessages chosen={param} jury={workspace==='demo'} room={seg==='rooms'||seg==='relay'||incident==='room'}/>;
  else if(seg==='map'&&staff)screen=<section className="citizen-page workspace-page"><Geography token={staff.token} initial={param}/></section>;
  else if(staff&&isSection(seg))screen=<VeraWorkspace view={seg} chosen={param} demo={false}/>;
  else if(seg==='desk'||seg==='fieldmap'||seg==='priority'||seg==='orchestrator'||seg==='relay'||seg==='map')screen=<Department key={seg+'/'+(param||'')} mode={seg==='fieldmap'?'map':seg} initialCase={param} token={staff!.token}/>;
  else if(seg==='janvaani')screen=<CitizenMessages chosen={param} jury={workspace==='demo'} gateway/>;
  else if(seg==='performance')screen=<section className="citizen-page"><h1>Department performance</h1><Performance/></section>;
  else if(seg==='inspections'||seg==='evaluation')screen=<Oversight key={seg+'/'+(param||'')} initialQuarter={param} view={seg} token={staff!.token}/>;
  else if(seg==='state')screen=<State token={staff!.token}/>;
  else if(seg==='review'||(seg==='command'&&!legacy))screen=<CaseQueue key={param} initialCase={param} credential={staff!.token}/>;
  else if(restricted)screen=<Tools key={seg} view={seg} staff={staff!}/>;
  else if(seg==='history')screen=<CaseHistory key={param} chosen={param}/>;
  else if(seg==='community')screen=<Community key={param} issue={param}/>;
  else if(seg==='samman')screen=<JanSamman section={param}/>;
  else if(seg==='locations')screen=<Locations chosen={param} exercise={!!showcase}/>;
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
  const demoReset=legacy?<button onClick={()=>ask({title:'Reset the demo?',body:<p>Restore the fictional walkthrough in this browser.</p>,confirm:'Reset demo',tone:'danger',onConfirm:()=>{reset();navigate('/');toast({tone:'success',text:'Demo reset. Simulated data restored.'});}})}>Reset demo</button>:juryAvailable?<a href="/jury-workspace/">Jury workspace</a>:null;
  return <InterfaceContext.Provider value={{locale,setLocale,staff}}><PortalShell key={(staff?.identity||'public')+(workspace==='demo'?'-exercise':'')} segment={seg} onLogout={logout} reset={demoReset} exercise={showcase&&<aside className="recording-banner"><details><summary>Demo environment</summary><div>
    {!featured.length&&location.port==='5174'&&<a href="http://localhost:5188/#home">Open five jury cases and rankings</a>}
    {featured.map(scene=><button disabled={enteringDesk} key={scene.slug} onClick={()=>staff?void openDesk(scene):openReceipt(scene)}>{scene.title}</button>)}
    <a href={'#history/'+pathFor(showcase.active).slice(7)}>Repair receipt</a><a href={'#history/'+pathFor(showcase.multi).slice(7)}>Split tickets</a>
    <button onClick={()=>void demoRole('water')}>Water desk</button><button onClick={()=>void demoRole('medical')}>Medical desk</button><button onClick={()=>void demoRole('supervisor')}>Exercise supervisor</button>
    <button onClick={()=>void demoRole('officer')}>Central triage officer</button><button onClick={()=>void demoRole('water-reviewer')}>Urban water reviewer</button>
    <button onClick={()=>{logout();location.hash='#samman';}}>Citizen view</button>
    <button onClick={()=>ask({title:'Reset the fictional recording?',body:<p>Restore this fictional jury workspace to the seeded starting point.</p>,confirm:'Restore exercise',tone:'danger',onConfirm:async()=>{try{await request('/showcase/reset',{},{});workspaceSession.clear();location.hash='#samman';location.reload();}catch{setExerciseError('Reset failed. Please retry.');}}})}>Reset recording</button>
    </div></details></aside>}>

    {exerciseError&&<p role="alert">{exerciseError}</p>}
    {presentationAvailable&&(['home','desk','profile','report','community'].includes(seg))&&<div className="citizen-page"><strong>{words(locale,'Public citizen service','सार्वजनिक नागरिक सेवा')}</strong><p><a className="primary-link" href={'/presentation/#'+seg}>{words(locale,'Open protected presentation workspace','सुरक्षित प्रस्तुति कार्यक्षेत्र खोलें')}</a></p></div>}
    {workspace==='presentation'&&<p className="recording-banner">{words(locale,'UP RISE · Presentation workspace','UP RISE · प्रस्तुति कार्यक्षेत्र')}{seg==='profile'&&revision&&<small> · {location.hostname} · {revision}</small>}
      {staff?.role==='desk'&&<button type="button" className="quiet-btn" onClick={()=>{logout();location.hash='#desk';}}>{words(locale,'Switch to central intake with your demo PIN','डेमो पिन से केंद्रीय शिकायत कक्ष खोलें')}</button>}</p>}
    {featured.length>0&&(seg==='home'||(seg==='overview'&&staff)||((seg==='desk'&&staff||seg==='history')&&selectedScene))&&
      <JuryCases scenes={featured} selected={seg==='desk'||seg==='history'?param:undefined}
        busy={enteringDesk} openDesk={scene=>void openDesk(scene)} openReceipt={openReceipt}/>}
    <Suspense fallback={<p className="citizen-page" role="status">Loading workspace…</p>}>{screen}</Suspense></PortalShell>{node}</InterfaceContext.Provider>;
}
import {useLiveUpdates} from './lib/live';
import Community from './screens/Community';
