import { useEffect, useState } from 'react';
import { ArrowDownToLine, ArrowRight, ArrowUpRight, BadgeCheck, Camera, ChevronRight, CircleHelp, FileSearch, Headphones, Landmark, MapPin, Mic, PencilLine, PhoneCall, ShieldCheck, Siren, UserRound } from 'lucide-react';
import CitizenAccount from './CitizenAccount';
import { requestVoiceEntry, useInterface, words } from '../lib/interface';
import { pathFor, receipts, startNewIntake } from '../lib/live';

export function CitizenHome(){
  const {locale}=useInterface(); const t=(en:string,hi:string)=>words(locale,en,hi);
  const saved=receipts();
  return <div className="citizen-page">
    <div className="page-title citizen-heading"><div>
      <h1>{t('Citizen dashboard','नागरिक डैशबोर्ड')}</h1></div><span className="place-tag"><MapPin size={15}/>{t('Uttar Pradesh','उत्तर प्रदेश')}</span></div>
    <section className="citizen-hero">
      <img src={import.meta.env.BASE_URL+'lucknow.webp'} alt="" width="960" height="719" fetchPriority="high" />
      <div className="hero-content"><div className="hero-label"><Landmark size={17}/>{t('Citizen services · Uttar Pradesh','नागरिक सेवाएँ · उत्तर प्रदेश')}</div>
      <h2 lang="hi">आपकी आवाज़,<br/>हमारा प्रयास</h2><p>{t('Tell us what happened in your own language.','अपनी भाषा में बताइए, क्या हुआ।')}</p>
      <a href="#report/voice" className="voice-link" onClick={requestVoiceEntry}><Mic size={22}/>{t('Speak to TRIVENI','त्रिवेणी से बोलें')}<ArrowRight size={19}/></a></div>
      <span className="photo-caption"><MapPin size={13}/>{t('Rumi Darwaza, Lucknow','रूमी दरवाज़ा, लखनऊ')}</span>
    </section>
    <div className="intake-shortcuts">
      <a href="#report/text"><span className="service-icon"><PencilLine/></span><span><strong>{t('Type issue','समस्या लिखें')}</strong><small>{t('Write a complaint','लिखकर शिकायत दर्ज करें')}</small></span><ChevronRight/></a>
      <a href="#report/photo"><span className="service-icon"><Camera/></span><span><strong>{t('Upload photo','फ़ोटो जोड़ें')}</strong><small>{t('Attach evidence to a report','शिकायत के साथ साक्ष्य दें')}</small></span><ChevronRight/></a>
    </div>
    <h2 className="section-title">{t('Quick access','त्वरित सेवाएँ')}</h2><div className="quick-grid">
      <a href="tel:112" className="service-card emergency-card"><div className="card-top"><span className="service-icon"><Siren/></span><span className="number-pill"><PhoneCall size={13}/>112</span></div><h3>{t('Emergency assistance','आपातकालीन सहायता')}</h3><p>{t('Immediate danger? Contact 112.','तत्काल खतरा है? 112 पर कॉल करें।')}</p><span className="card-link">{t('Call emergency services','आपातकालीन कॉल करें')} <ArrowUpRight size={16}/></span></a>
      <a href="#history" className="service-card"><div className="card-top"><span className="service-icon"><FileSearch/></span><ArrowUpRight size={18}/></div><h3>{t('Track your complaint','शिकायत की स्थिति')}</h3><p>{t('View progress and department updates.','प्रगति और विभाग की जानकारी देखें।')}</p><span className="card-link">{t('Open tracking','स्थिति देखें')} <ArrowRight size={16}/></span></a>
      <a href="#samman" className="service-card honour-card"><div className="card-top"><span className="service-icon"><BadgeCheck/></span><ArrowUpRight size={18}/></div><h3>{t('Jan Samman','जन सम्मान')}</h3><p>{t('See your verified civic contributions.','अपने सत्यापित नागरिक योगदान देखें।')}</p><span className="card-link">{t('View contributions','योगदान देखें')} <ArrowRight size={16}/></span></a>
    </div>
    <div className="intake-shortcuts"><a href="#report/emergency" onClick={startNewIntake}><Siren/><span>{t('Report an emergency · RELAY','आपात रिपोर्ट और RELAY संवाद')}</span><ChevronRight/></a>
    <a href="#jury"><Landmark/><span>{t('Explore TRIVENI AI — Jury Demonstration','त्रिवेणी एआई का जूरी प्रदर्शन')}</span><ChevronRight/></a></div>
    <div className="intake-shortcuts"><a href="#vera/overview"><ShieldCheck/><span><strong>VERA Command Center</strong><small>{t('Explore the fictional incident workspace','काल्पनिक घटना कार्यक्षेत्र देखें')}</small></span><ChevronRight/></a><a href="#janvaani"><Headphones/><span><strong>JanVaani</strong><small>{t('Telephone, WhatsApp and audio assistance','फ़ोन, व्हाट्सऐप और ऑडियो सहायता')}</small></span><ChevronRight/></a></div>
    <a href="#impact" className="quiet-btn">{t('Impact, public updates and pilot roadmap','प्रभाव, जन अपडेट और पायलट योजना')}</a>
    {!!saved.length&&<section className="panel p-4"><h2>{t('Latest saved receipt','नवीनतम रसीद')}</h2><a className="break-all underline" href="#history">{pathFor(saved[0]).slice(7)}</a></section>}
    <div className="assist-line"><Headphones size={19}/><span>{t('Grievance assistance','शिकायत सहायता')}</span><a href="tel:1076">1076</a><a href="https://jansunwai.up.nic.in/" rel="noreferrer">Jansunwai <ArrowUpRight size={14}/></a></div>
  </div>;
}

type InstallPrompt=Event & {prompt:()=>Promise<void>;userChoice:Promise<{outcome:string}>};
let available:InstallPrompt|null=null;
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();available=event as InstallPrompt;window.dispatchEvent(new Event('triveni-install'));});
window.addEventListener('appinstalled',()=>{available=null;window.dispatchEvent(new Event('triveni-install'));});
export function Profile(){
  const {locale,setLocale}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi);
  const [theme,setTheme]=useState(()=>localStorage.getItem('triveni-theme')||'light');
  const [prompt,setPrompt]=useState(available),[installed,setInstalled]=useState(()=>matchMedia('(display-mode: standalone)').matches);
  useEffect(()=>{const update=()=>setPrompt(available),done=()=>setInstalled(true);window.addEventListener('triveni-install',update);window.addEventListener('appinstalled',done);return()=>{window.removeEventListener('triveni-install',update);window.removeEventListener('appinstalled',done);};},[]);
  return <div className="citizen-page profile"><h1>{t('Citizen profile','नागरिक प्रोफ़ाइल')}</h1>
    <section className="service-card"><UserRound/><h2>{t('Citizen access','नागरिक प्रवेश')}</h2><p>{t('Your private receipts give you access to your complaints from this browser tab.','इस टैब में आपकी निजी रसीदों से शिकायतें खुलती हैं।')}</p><a href="#history">{t('Manage receipts','रसीदें देखें')} →</a>
    <label>{t('Interface language','इंटरफ़ेस भाषा')}<select className="field" value={locale} onChange={e=>setLocale(e.target.value as 'en'|'hi')}><option value="en">English</option><option value="hi">हिन्दी</option></select></label></section>
    <label>{t('Appearance','दिखावट')}<select className="field" value={theme} onChange={e=>{setTheme(e.target.value);localStorage.setItem('triveni-theme',e.target.value);document.documentElement.dataset.theme=e.target.value;}}><option value="light">Warm ivory</option><option value="dark">Dark charcoal</option></select></label>
    <CitizenAccount/><section className="service-card"><ArrowDownToLine/><h2>{t('Install TRIVENI AI','त्रिवेणी एआई इंस्टॉल करें')}</h2>{installed?<p>{t('Running as an installed app.','इंस्टॉल किया हुआ ऐप चल रहा है।')}</p>:prompt?<button className="primary-link" onClick={async()=>{try{await prompt.prompt();await prompt.userChoice;}finally{available=null;setPrompt(null);}}}>{t('Install app','ऐप इंस्टॉल करें')}</button>:<p>{t('In Android Chrome, open the browser menu and choose Install app or Add to Home screen. Installation requires HTTPS or localhost.','Android Chrome मेनू में ऐप इंस्टॉल करें या होम स्क्रीन पर जोड़ें चुनें। HTTPS या localhost ज़रूरी है।')}</p>}</section>
    <section className="service-card"><ShieldCheck/><h2>{t('Staff access','कर्मचारी प्रवेश')}</h2><a href="#desk">{t('Sign in to the department workspace','विभागीय कार्यक्षेत्र खोलें')} →</a></section>
    <section className="service-card"><CircleHelp/><h2>{t('Demonstration resources','प्रदर्शन संसाधन')}</h2><a href="#samples">Sample cases</a><a href="#walkthroughReport">Try the fictional walkthrough</a></section>
    <details className="panel p-4"><summary>Home photograph credit</summary><p>Rumi Darwaza in Lucknow by Iamaritraghosh. Resized, cropped and tinted for TRIVENI. The photograph and this adaptation are licensed under CC BY-SA 4.0.</p><a href="https://commons.wikimedia.org/wiki/File:Rumi_Darwaza_in_Lucknow.jpg">Original photograph</a> · <a href="https://creativecommons.org/licenses/by-sa/4.0/">License</a></details></div>;
}
