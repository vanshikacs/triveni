import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Award, Bell, BookOpen, ChartNoAxesCombined, CheckCheck, ChevronDown, ChevronRight, CircleUserRound, ClipboardList, FileBarChart2, FilePenLine, FileSearch, Fingerprint, Globe2, House, Landmark, LayoutDashboard, LogIn, LogOut, MapPinned, Menu, MessagesSquare, Phone, ShieldCheck, SlidersHorizontal, WifiOff, X, type LucideIcon } from 'lucide-react';
import { useInterface, words } from '../lib/interface';
import { request, receipts, headersFor, pathFor, type LiveCase } from '../lib/live';
import { human, useTask } from '../lib/workflow';
import directory from '../../data/department_directory.json';

type NavItem=[string,string,string,LucideIcon];
const citizen:NavItem[]=[
 ['home','Home','होम',House],['report','Report an Issue','शिकायत दर्ज करें',FilePenLine],['history','My Complaints','मेरी शिकायतें',FileSearch],['locations','Incident Map','घटना मानचित्र',MapPinned],['messages','Messages','संदेश',MessagesSquare],['samman','Jan Samman','जन सम्मान',Award],['profile','My Profile','मेरी प्रोफ़ाइल',CircleUserRound],['help','Help and Support','सहायता',BookOpen]
];
const staffNav:NavItem[]=[
 ['overview','Overview','अवलोकन',LayoutDashboard],['priority','Assigned Incidents','आवंटित घटनाएँ',ClipboardList],['orchestrator','Response Orchestrator','कार्रवाई समन्वय',SlidersHorizontal],['map','Incident Map','घटना मानचित्र',MapPinned],['messages','Messages','संदेश',MessagesSquare],['authorities','Departments','विभाग',Landmark],['analytics','Performance and Analytics','प्रदर्शन और विश्लेषण',ChartNoAxesCombined],['reports','Reports and Audit','रिपोर्ट और ऑडिट',FileBarChart2]
];
const groups:Record<string,[string,string][]>={
 priority:[['priority','Incident queue'],['desk','Casework and service levels'],['command','Review and corrections']],
 analytics:[['analytics','Overview'],['performance','Department Performance'],['inspections','Quarterly Intelligence'],['evaluation','AI Evaluation'],['state','State performance'],['health','System health']],
 reports:[['reports','Incident register'],['audit','Audit history']],
 map:[['map','Incident locations'],['fieldmap','Responder positions']]
};
export const restrictedRoutes=new Set([...staffNav.map(n=>n[0]).filter(k=>k!=='messages'),...Object.values(groups).flat().map(n=>n[0]),'rooms','updates','relay','review']);
export const stateOnly=new Set(['state']);
export function Brand(){
  return <span className="brand"><span className="brand-emblem"><svg viewBox="0 0 48 48" fill="none" aria-hidden="true"><g stroke="currentColor" strokeWidth="3.6" strokeLinecap="round"><path d="M9 12c13 0 14 16 30 16"/><path d="M9 21c11 0 15 13 30 13"/><path d="M9 30c10 0 15 9 30 9"/></g><circle cx="34" cy="13" r="4" fill="#e7bc8f"/></svg></span><span>TRIVENI <b>AI</b></span></span>;
}
export function PortalShell({segment,onLogout,children,reset}:{segment:string;onLogout:()=>void;children:ReactNode;reset:ReactNode}){
  const {staff,locale,setLocale}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi);
  const [online,setOnline]=useState(navigator.onLine),[notifications,setNotifications]=useState<string[]>([]),[loaded,setLoaded]=useState(false);
  const [notices,setNotices]=useState<{id:number;case_id:string;event:string;ack:number|null}[]>([]);
  const [badges,setBadges]=useState(localStorage.getItem('triveni-notifications')!=='false');
  useEffect(()=>{const f=()=>setBadges(localStorage.getItem('triveni-notifications')!=='false');window.addEventListener('triveni-preferences',f);return()=>window.removeEventListener('triveni-preferences',f);},[]);
  const [updates,setUpdates]=useState(0);
  useEffect(()=>{const changed=()=>setUpdates(n=>n+1);window.addEventListener('triveni-record-updated',changed);return()=>window.removeEventListener('triveni-record-updated',changed);},[]);
  const task=useTask(),drawer=useRef<HTMLDialogElement>(null),alerts=useRef<HTMLDialogElement>(null);
  useEffect(()=>{const check=()=>setOnline(navigator.onLine);window.addEventListener('online',check);window.addEventListener('offline',check);return()=>{window.removeEventListener('online',check);window.removeEventListener('offline',check);};},[]);
  useEffect(()=>{drawer.current?.close();alerts.current?.close();},[segment,staff]);
  const items=staff?staffNav.filter(([key])=>!stateOnly.has(key)||staff.role==='reviewer'):citizen;
  const parent=staff?(Object.keys(groups).find(k=>groups[k].some(([route])=>route===segment))||(['rooms','updates','relay'].includes(segment)?'messages':segment)):segment;
  const active=items.find(([id])=>id===parent);
  const account=staff?(staff.role==='desk'?staff.identity:staff.role==='reviewer'?t('State reviewer','राज्य समीक्षक'):t('Central officer','केंद्रीय अधिकारी')):t('Citizen','नागरिक');
  const subtitle=staff?(directory.departments.find(d=>d.id===staff.department)?.name||t('Verified staff','सत्यापित कर्मचारी')):t('Personal workspace','निजी कार्यक्षेत्र');
  const links=(group:NavItem[])=>group.map(([key,en,hi,Icon])=><a key={key} className={parent===key?'selected':''} href={'#'+key} aria-current={parent===key?'page':undefined}><Icon size={19}/><span>{t(en,hi)}</span>{parent===key&&<i/>}</a>);
  function sidebar(){return <><a className="brand-link" href={staff?'#overview':'#home'}><Brand/></a><div className="rail-inner"><p className="nav-caption">{staff?t('OPERATIONS','संचालन'):t('CITIZEN SERVICES','नागरिक सेवाएँ')}</p><nav className="rail-nav" aria-label="Portal navigation">{links(items)}</nav></div>
    <div className="rail-foot">{staff&&<div className="rail-identity"><ShieldCheck size={16}/><span>{account}<small>{subtitle}</small></span></div>}{staff?<button onClick={onLogout}><LogOut size={18}/>{t('Sign out','साइन आउट')}</button>:<a href="#overview"><LogIn size={18}/>{t('Staff sign in','कर्मचारी प्रवेश')}<ChevronRight size={15}/></a>}<span><i className={online?'online-dot':'offline-dot'}/>{online?t('Connected','नेटवर्क उपलब्ध'):t('Offline','ऑफ़लाइन')}</span></div></>;}
  function openAlerts(){alerts.current?.showModal();setLoaded(false);setNotifications([]);void task.run(async()=>{
    if(staff){setNotices(await request<typeof notices>('/officer/notifications',{Authorization:'Bearer '+staff.token}));}
    else{const result=await Promise.all(receipts().slice(0,4).map(async r=>{const c=await request<LiveCase>(pathFor(r),headersFor(r));return c.id+' · '+human(c.stage);}));setNotifications(result);}
    setLoaded(true);setUpdates(0);
  });}
  const bottom=['Home','Report','Track','Samman','Profile'],bottomHi=['होम','रिपोर्ट','स्थिति','सम्मान','प्रोफ़ाइल'];
  return <div className="portal-shell"><a href="#main" className="skip" onClick={e=>{e.preventDefault();document.querySelector<HTMLElement>('#main')?.focus();}}>{t('Skip to content','मुख्य सामग्री पर जाएँ')}</a>
    <aside className="sidebar">{sidebar()}</aside><div className="portal-body"><header className="utility-bar">
      <div className="breadcrumbs"><LayoutDashboard size={16}/><span>{staff?t('Workspace','कार्यक्षेत्र'):t('Citizen portal','नागरिक पोर्टल')}</span><ChevronRight size={14}/><strong>{active?t(active[1],active[2]):segment==='home'?t('Home','होम'):t('Workspace','कार्यक्षेत्र')}</strong></div>
      <div className="mobile-brand">{<button className="icon-control" aria-label="Open navigation" onClick={()=>drawer.current?.showModal()}><Menu/></button>}<a href={staff?'#overview':'#home'}><Brand/></a></div>
      <div className="utility-actions"><a className="header-112" href="tel:112" aria-label="Emergency / आपातकाल · Call 112"><Phone size={15}/>112</a>
      <label className="lang-control"><Globe2 size={16}/><select aria-label="Interface language" value={locale} onChange={e=>setLocale(e.target.value as 'en'|'hi')}><option value="en">English</option><option value="hi">हिन्दी</option></select><ChevronDown size={12}/></label>
      <button className="icon-control" onClick={openAlerts} aria-label={t('Notifications','सूचनाएँ')}><Bell size={19}/>{(badges||staff)&&updates>0&&<span className="notice-count" aria-label={updates+' saved updates'}>{updates>9?'9+':updates}</span>}</button>
      <div className="account-chip">{staff?<ShieldCheck size={20}/>:<CircleUserRound size={20}/>}<span><strong>{account}</strong><small>{subtitle}</small></span></div></div></header>
      {!online&&<div className="offline-strip" role="status"><WifiOff size={17}/>{t('Offline. Keep your draft and reconnect to submit.','ऑफ़लाइन। ड्राफ्ट रखें और भेजने के लिए दोबारा कनेक्ट करें।')}</div>}
      <main id="main" data-route={segment} tabIndex={-1}>{staff&&groups[parent]&&<nav className="context-tabs" aria-label="Workspace sections">{groups[parent].filter(([k])=>!stateOnly.has(k)||staff.role==='reviewer').map(([k,label])=><a href={'#'+k} key={k} aria-current={segment===k?'page':undefined}>{label}</a>)}</nav>}{children}</main>
      <footer className="site-foot"><span><ShieldCheck size={15}/> {t('TRIVENI AI · Demonstration environment','त्रिवेणी एआई · प्रदर्शन परिवेश')}</span><span><a href="tel:1076">1076</a> · <a href="https://jansunwai.up.nic.in/">Jansunwai</a> · <a href="#walkthroughReport">Try the fictional walkthrough</a></span>{reset}</footer>
    </div>
    {!staff&&<nav className="bottom-nav" aria-label="Citizen mobile navigation">{citizen.filter(([k])=>['home','report','history','samman','profile'].includes(k)).map(([key,,,Icon],i)=><a href={'#'+key} key={key} className={key===segment?'selected':''} aria-current={key===segment?'page':undefined}><Icon size={21}/>{t(bottom[i],bottomHi[i])}</a>)}</nav>}
    <dialog ref={drawer} className="drawer"><button aria-label="Close navigation" className="icon-control close-btn" onClick={()=>drawer.current?.close()}><X/></button>{sidebar()}</dialog>
    <dialog ref={alerts} className="notification-dialog"><div className="flex justify-between items-center"><h2><CheckCheck size={21}/> {t('Recent updates','नवीनतम अपडेट')}</h2><button className="icon-control" onClick={()=>alerts.current?.close()} aria-label="Close updates"><X/></button></div>
    {task.busy&&<p role="status">Loading updates…</p>}{task.error&&<p role="alert">{task.error} <button className="underline" onClick={openAlerts}>Retry</button></p>}{loaded&&!notifications.length&&!notices.length&&<p>{t('No updates for this workspace yet.','अभी कोई अपडेट नहीं है।')}</p>}<ul>{notifications.map((s,i)=><li key={i}><Fingerprint size={16}/>{s}</li>)}</ul>{staff&&notices.map(n=><article key={n.id}><a href={'#messages/'+n.case_id}>{n.case_id}</a> · {human(n.event)} {n.ack?<button disabled>Acknowledged</button>:<button disabled={task.busy} onClick={()=>void task.run(async()=>{await request('/officer/notifications/'+n.id+'/ack',{Authorization:'Bearer '+staff.token},{});setNotices(prev=>prev.map(v=>v.id===n.id?{...v,ack:Date.now()}:v));})}>Acknowledge</button>}</article>)}</dialog></div>;
}
