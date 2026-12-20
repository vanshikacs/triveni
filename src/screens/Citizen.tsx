import { workspaceSession } from '../lib/workspace';
import {useCaseDirectory} from '../lib/caseDirectory';
import {human} from '../lib/workflow';
import Preferences from './Preferences';
import { useEffect, useState } from 'react';
import { ArrowDownToLine, ArrowRight, ArrowUpRight, BadgeCheck, CircleHelp, FileSearch, Headphones, Landmark, MapPin, PencilLine, PhoneCall, ShieldCheck, UserRound } from 'lucide-react';
import CitizenAccount from './CitizenAccount';
import { useInterface, words } from '../lib/interface';
import { headersFor, pathFor, receipts, request, startNewIntake } from '../lib/live';

export function CitizenHome(){
  const {locale}=useInterface(); const t=(en:string,hi:string)=>words(locale,en,hi);
  const {rows,busy,error}=useCaseDirectory();
  const [points,setPoints]=useState<number|null>(null),[unread,setUnread]=useState<number|null>(null);
  useEffect(()=>{let active=true;
    async function load(){
      try{const counts=await Promise.all(receipts().map(async t=>{
        const {unread}=await request<{unread:Record<string,number>}>(pathFor(t)+'/communications',headersFor(t));
        return unread.official+unread.private;
      }));if(active)setUnread(counts.reduce((a,b)=>a+b,0));}catch{if(active)setUnread(null);}
      const token=workspaceSession.getItem('triveni-citizen-session');
      if(token)try{const result=await request<{points:number}>('/citizen/contributions',{Authorization:'Bearer '+token});if(active)setPoints(result.points);}catch{if(active)setPoints(null);}
    }void load();const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void load();},30000);
    window.addEventListener('focus',load);window.addEventListener('triveni-record-updated',load);
    return()=>{active=false;clearInterval(timer);window.removeEventListener('focus',load);window.removeEventListener('triveni-record-updated',load);};},[]);
  const owned=rows.filter(r=>receipts().some(t=>pathFor(t)==='/cases/'+r.id)), latest=[...owned].sort((a,b)=>(b.received||0)-(a.received||0))[0];
  return <div className="citizen-page">
    <div className="page-title citizen-heading"><div>
      <h1>{t('Citizen dashboard','नागरिक डैशबोर्ड')}</h1></div><span className="place-tag"><MapPin size={15}/>{t('Uttar Pradesh','उत्तर प्रदेश')}</span></div>
    <section className="citizen-hero">
      <img src={import.meta.env.BASE_URL+'lucknow.webp'} alt="" width="960" height="719" fetchPriority="high" />
      <div className="hero-content"><div className="hero-label"><Landmark size={17}/>{t('Citizen services · Uttar Pradesh','नागरिक सेवाएँ · उत्तर प्रदेश')}</div>
      <h2 lang="hi">आपकी आवाज़,<br/>हमारा प्रयास</h2><p>{t('Report a problem in your own language. TRIVENI AI helps it reach the right department.','अपनी भाषा में समस्या बताएं। त्रिवेणी एआई इसे सही विभाग तक पहुँचाने में मदद करता है।')}</p>
      <a href="#report" className="voice-link" onClick={startNewIntake}><PencilLine size={22}/>{t('Report an Issue','समस्या दर्ज करें')}<ArrowRight size={19}/></a></div>
      <span className="photo-caption"><MapPin size={13}/>{t('Rumi Darwaza, Lucknow','रूमी दरवाज़ा, लखनऊ')}</span>
    </section>
    <div className="quick-grid">{[
      ['history',t('Track my complaints','शिकायत की स्थिति'),FileSearch],['locations',t('View incident map','घटना मानचित्र'),MapPin],
      ['messages',t('View messages','संदेश देखें'),Headphones],['samman',t('Jan Samman','जन सम्मान'),BadgeCheck]
    ].map(([id,label,Icon])=>{const ActionIcon=Icon as typeof FileSearch;return <a className="service-card" href={'#'+id} key={String(id)}><ActionIcon/><strong>{String(label)}</strong></a>;})}</div>
    <a className="service-card local-entry" href="#community"><MapPin/><div><strong>{t('Local civic activity','स्थानीय नागरिक गतिविधि')}</strong><p>{t('Review nearby issues and share what you observed.','आस-पास की समस्याएँ देखें और अपना अनुभव साझा करें।')}</p></div><ArrowRight/></a>
    <a className="quiet-btn" href="tel:112"><PhoneCall size={16}/>{t('Immediate danger? Call 112','तत्काल खतरा? 112 पर कॉल करें')}</a>
    <section className="panel p-4"><h2>{t('My overview','मेरा विवरण')}</h2>{busy?<p>{t('Loading your receipts…','आपकी रसीदें लोड हो रही हैं…')}</p>:error?<p role="alert">{t('Some receipt updates could not be loaded.','कुछ रसीदों की जानकारी लोड नहीं हो सकी।')}</p>:<>
      <div className="metric-grid">{[[t('Active complaints','सक्रिय शिकायतें'),owned.filter(r=>!['verified','confirmed','rejected'].includes(r.status)).length],[t('Resolved complaints','निस्तारित शिकायतें'),owned.filter(r=>['verified','confirmed'].includes(r.status)).length],[t('Unread department messages','विभाग के अपठित संदेश'),unread??'—'],[t('Recognition points','सम्मान अंक'),points??'—']].map(([k,v])=><article key={k}><strong>{v}</strong><span>{k}</span></article>)}</div>
      {latest?<p>{t('Latest complaint','नवीनतम शिकायत')} · <a href={'#history/'+latest.id}>{human(latest.title)} · {human(latest.status)}</a></p>:<p>{t('Your first complaint and its updates will appear here.','आपकी पहली शिकायत और उसकी नई जानकारी यहाँ दिखेगी।')}</p>}</>}</section>
    <a className="quiet-btn" href="#jury">Jury demonstration</a>
    <div className="assist-line"><Headphones size={19}/><span>{t('Grievance assistance','शिकायत सहायता')}</span><a href="tel:1076">1076</a><a href="https://jansunwai.up.nic.in/" rel="noreferrer">Jansunwai <ArrowUpRight size={14}/></a></div>
  </div>;
}

type InstallPrompt=Event & {prompt:()=>Promise<void>;userChoice:Promise<{outcome:string}>};
let available:InstallPrompt|null=null;
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();available=event as InstallPrompt;window.dispatchEvent(new Event('triveni-install'));});
window.addEventListener('appinstalled',()=>{available=null;window.dispatchEvent(new Event('triveni-install'));});
export function Profile(){
  const {locale}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi);
  const [theme,setTheme]=useState(()=>localStorage.getItem('triveni-theme')||'light');
  const [prompt,setPrompt]=useState(available),[installed,setInstalled]=useState(()=>matchMedia('(display-mode: standalone)').matches);
  useEffect(()=>{const update=()=>setPrompt(available),done=()=>setInstalled(true);window.addEventListener('triveni-install',update);window.addEventListener('appinstalled',done);return()=>{window.removeEventListener('triveni-install',update);window.removeEventListener('appinstalled',done);};},[]);
  return <div className="citizen-page profile"><h1>{t('My Profile','मेरी प्रोफ़ाइल')}</h1><CitizenAccount/><Preferences/>
    <section className="service-card"><UserRound/><h2>{t('Citizen access','नागरिक प्रवेश')}</h2><p>{t('Your private receipts give you access to your complaints from this browser tab.','इस टैब में आपकी निजी रसीदों से शिकायतें खुलती हैं।')}</p><a href="#history">{t('Manage receipts','रसीदें देखें')} →</a>
</section>
    <label>{t('Appearance','दिखावट')}<select className="field" value={theme} onChange={e=>{setTheme(e.target.value);localStorage.setItem('triveni-theme',e.target.value);document.documentElement.dataset.theme=e.target.value;}}><option value="light">Warm ivory</option><option value="dark">Dark charcoal</option></select></label>
    <section className="service-card"><ArrowDownToLine/><h2>{t('Install TRIVENI AI','त्रिवेणी एआई इंस्टॉल करें')}</h2>{installed?<p>{t('Running as an installed app.','इंस्टॉल किया हुआ ऐप चल रहा है।')}</p>:prompt?<button className="primary-link" onClick={async()=>{try{await prompt.prompt();await prompt.userChoice;}finally{available=null;setPrompt(null);}}}>{t('Install app','ऐप इंस्टॉल करें')}</button>:<p>{t('In Android Chrome, open the browser menu and choose Install app or Add to Home screen. Installation requires HTTPS or localhost.','Android Chrome मेनू में ऐप इंस्टॉल करें या होम स्क्रीन पर जोड़ें चुनें। HTTPS या localhost ज़रूरी है।')}</p>}</section>
    <section className="service-card"><ShieldCheck/><h2>{t('Staff access','कर्मचारी प्रवेश')}</h2><a href="#desk">{t('Sign in to the department workspace','विभागीय कार्यक्षेत्र खोलें')} →</a></section>
    <section className="service-card"><CircleHelp/><h2>{t('Demonstration resources','प्रदर्शन संसाधन')}</h2><a href="#samples">Sample cases</a><a href="#walkthroughReport">Try the fictional walkthrough</a></section>
    <details className="panel p-4"><summary>Home photograph credit</summary><p>Rumi Darwaza in Lucknow by Iamaritraghosh. Resized, cropped and tinted for TRIVENI. The photograph and this adaptation are licensed under CC BY-SA 4.0.</p><a href="https://commons.wikimedia.org/wiki/File:Rumi_Darwaza_in_Lucknow.jpg">Original photograph</a> · <a href="https://creativecommons.org/licenses/by-sa/4.0/">License</a></details></div>;
}
