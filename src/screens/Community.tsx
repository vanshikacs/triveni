import {useEffect,useState} from 'react';
import {Bell,Camera,MapPin,MessageCircle} from 'lucide-react';
import lgd from '../../data/lgd_up.json';
import {api,citizenToken,request} from '../lib/live';
import {workspaceSession} from '../lib/workspace';
import {dateTime,errorText,human,readPhoto,useTask} from '../lib/workflow';
import {useInterface,words} from '../lib/interface';

export type LocalNotice={id:number;issue:string;action:string;seen:number;created:number;category:string;locality:string};
export type LocalFeed={preferences:{locality:string;enabled:number}|null;unread:number;items:LocalNotice[];push_key:string|null;next_before:number|null};
type Observation={kind:string;comment:string;state:string;revision:number;photo:number};
type Issue={id:string;category:string;title:string;source:string;visual_summary?:string|null;locality:string;status:string;photo:boolean;received:number;counts:Record<string,number>;mine:Observation|null};
const kinds=[['observed','I have also observed this issue','मैंने भी यह समस्या देखी है'],['information','I can provide additional information','मैं और जानकारी दे सकता हूँ'],
  ['dispute','This may be incorrect or outdated','जानकारी गलत या पुरानी हो सकती है'],['unsure','I am not sure','मुझे निश्चित जानकारी नहीं है']];
const titles:Record<string,string[]>={road:['Road condition','सड़क की स्थिति'],water:['Water infrastructure','जल व्यवस्था'],sanitation:['Sanitation issue','सफ़ाई की समस्या'],streetlight:['Streetlight issue','सड़क की बत्ती'],power:['Power infrastructure','बिजली व्यवस्था']};
const statusText:Record<string,string[]>={new:['Awaiting official review','अधिकारी की समीक्षा लंबित'],acknowledged:['Accepted for processing','कार्रवाई के लिए स्वीकृत'],assigned:['Assigned','कार्य सौंपा गया'],in_progress:['Repair in progress','मरम्मत जारी'],awaiting_feedback:['Repair submitted for feedback','मरम्मत पर प्रतिक्रिया लंबित'],verified:['Resolved','निस्तारित'],reopened:['Reopened','फिर से खोली गई']};
const updated=()=>window.dispatchEvent(new Event('triveni-record-updated'));

function useResource<T>(path:string,token:string):{data?:T;error?:string}{
  const [state,set]=useState<{key:string;data?:T;error?:string}>();
  const key=path+token;
  useEffect(()=>{
    if(!path||!token)return;
    const abort=new AbortController();let seq=0;
    const load=async()=>{const id=++seq;try{
      const data=await request<T>(path,{Authorization:'Bearer '+token},undefined,abort.signal);
      if(!abort.signal.aborted&&id===seq)set({key,data});
    }catch(e){if(!abort.signal.aborted&&id===seq)set({key,error:errorText(e)});}};
    void load();window.addEventListener('triveni-record-updated',load);const timer=setInterval(load,30000);
    return()=>{abort.abort();clearInterval(timer);window.removeEventListener('triveni-record-updated',load);};
  },[path,token,key]);
  return state?.key===key?state:{};
}

function PrivateImage({path,token,alt}:{path:string;token:string;alt:string}){
  const [url,set]=useState(''),[error,fail]=useState('');
  useEffect(()=>{const controller=new AbortController();let object='';
    void fetch(api+path,{headers:{Authorization:'Bearer '+token},signal:controller.signal,cache:'no-store'}).then(async r=>{
      if(!r.ok)throw Error('Photograph unavailable.');const blob=await r.blob();
      if(!controller.signal.aborted){object=URL.createObjectURL(blob);set(object);}
    }).catch(e=>{if(!controller.signal.aborted)fail(errorText(e));});
    return()=>{controller.abort();URL.revokeObjectURL(object);};
  },[path,token]);
  return url?<img className="local-photo" src={url} alt={alt}/>:<small role="status">{error||'Loading photograph…'}</small>;
}

async function enablePush(key:string,token:string){
  if(!window.isSecureContext||!('PushManager' in window)||!('serviceWorker' in navigator)||!('Notification' in window))throw Error('Device push requires a supported browser and HTTPS.');
  if(await Notification.requestPermission()!=='granted')throw Error('Device notifications are disabled. Updates remain in Local civic activity.');
  const reg=await navigator.serviceWorker.getRegistration();
  if(!reg?.active||reg.scope!==new URL('./',location.href).href)throw Error('Open the site again after its notification service is ready.');
  const bytes=Uint8Array.from(atob(key.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
  let sub=await reg.pushManager.getSubscription();
  const previous=sub?.options.applicationServerKey;
  if(sub&&((sub.expirationTime!==null&&sub.expirationTime<=Date.now())||
     (previous&&(previous.byteLength!==bytes.length||new Uint8Array(previous).some((b,i)=>b!==bytes[i]))))){
    await request('/citizen/local/push/remove',{Authorization:'Bearer '+token},{endpoint:sub.endpoint});
    if(!await sub.unsubscribe())throw Error('Could not renew this device subscription. Reopen the site and try again.');
    sub=null;
  }
  sub??=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:bytes});
  const {endpoint,keys}=sub.toJSON();await request('/citizen/local/push',{Authorization:'Bearer '+token},{endpoint,keys,receipt_updates:true});
}

function Inbox({token}:{token:string}){
  const {locale}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi);
  const [before,page]=useState(0);
  const {data,error}=useResource<LocalFeed>('/citizen/local?before='+before,token),task=useTask();
  const [area,setArea]=useState<string|null>(null),[message,say]=useState('');
  const chosen=area??data?.preferences?.locality??'';
  const auth={Authorization:'Bearer '+token};
  const [enrolled,setEnrolled]=useState(false);
  useEffect(()=>{
    let active=true;
    async function check(){
      if(!('serviceWorker' in navigator))return;
      const reg=await navigator.serviceWorker.getRegistration();
      const sub=await reg?.pushManager?.getSubscription();
      if(!sub)return;
      const result=await request<{subscribed:boolean}>('/citizen/local/push/status',{Authorization:'Bearer '+token},{endpoint:sub.endpoint});
      if(active)setEnrolled(result.subscribed);
    }
    void check().catch(()=>{});return()=>{active=false;};
  },[token]);
  return <><section className="local-panel"><h2><MapPin/> {t('My locality','मेरा क्षेत्र')}</h2>
    <label>{t('Locality for updates','सूचनाओं के लिए क्षेत्र')}<select className="field" value={chosen} onChange={e=>setArea(e.target.value)}>
      <option value="">{t('Choose locality','क्षेत्र चुनें')}</option>{lgd.entities.map(l=><option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
    <div className="local-actions"><button className="primary-link" disabled={!data||!chosen||task.busy} onClick={()=>void task.run(async()=>{
      await request('/citizen/local/preferences',auth,{locality:chosen,enabled:true});say(t('Local updates enabled','स्थानीय सूचनाएँ चालू हैं'));updated();
    })}>{t('Receive local updates','स्थानीय सूचनाएँ प्राप्त करें')}</button>{!!data?.preferences?.enabled&&<button className="quiet-btn" disabled={task.busy} onClick={()=>void task.run(async()=>{
      await request('/citizen/local/preferences',auth,{locality:chosen,enabled:false});say(t('Local updates paused','स्थानीय सूचनाएँ बंद हैं'));updated();
    })}>{t('Pause updates','सूचनाएँ रोकें')}</button>}</div>
    {data?.preferences?.enabled?<small>{t('Subscribed locality','चुना गया क्षेत्र')} · {lgd.entities.find(l=>l.id===data.preferences?.locality)?.name}</small>:null}
    {data?.push_key||enrolled?<><p>{t('Device notifications include your complaint updates and reports from your subscribed locality.','डिवाइस पर अपनी शिकायत और चुने हुए क्षेत्र की सूचनाएँ पाएं।')}</p><button className="quiet-btn" disabled={task.busy} onClick={()=>void task.run(async()=>{
      if(enrolled){
        const reg=await navigator.serviceWorker.getRegistration(),sub=await reg?.pushManager?.getSubscription();
        if(sub){await request('/citizen/local/push/remove',auth,{endpoint:sub.endpoint});await sub.unsubscribe();}
        setEnrolled(false);say(t('Device notifications disabled','डिवाइस सूचनाएँ बंद हैं'));
      }else if(data?.push_key){await enablePush(data.push_key,token);setEnrolled(true);say(t('Device subscription saved','डिवाइस सदस्यता सहेजी गई'));}
    })}>{enrolled?t('Disable device notifications','डिवाइस सूचनाएँ बंद करें'):t('Enable device notifications','डिवाइस सूचनाएँ चालू करें')}</button></>:
      data&&<small>{t('Updates appear here while the app is open.','ऐप खुला होने पर सूचनाएँ यहाँ दिखेंगी।')}</small>}
    <details><summary>{t('Check device delivery','डिवाइस पर सूचनाओं की जाँच')}</summary>
      <p>{t('Signed-in account','खाते में प्रवेश')} · {data?t('Connected','जुड़ा हुआ'):t('Checking','जाँच जारी')}</p>
      <p>{t('Background push service','पृष्ठभूमि पुश सेवा')} · {data?.push_key?t('Configured','कॉन्फ़िगर की गई'):t('Unconfigured','कॉन्फ़िगर नहीं है')}</p>
      <p>{t('Device permission','डिवाइस अनुमति')} · {'Notification' in window?Notification.permission:'Unavailable'}</p>
    </details>{message&&<p role="status">{message}</p>}</section>
    <section className="local-panel"><h2><Bell/>{t('Local notifications','स्थानीय सूचनाएँ')} {data&&<span className="local-count">{data.unread}</span>}</h2>
    {data&&!data.items.length&&<p>{t('Local reports will appear here when someone invites observations in your selected area.','आपके क्षेत्र में किसी सार्वजनिक समस्या पर जानकारी माँगे जाने पर सूचना यहाँ दिखेगी।')}</p>}
    {data?.items.map(n=><article className="local-notice" key={n.id}><div><small>{n.seen?t('Read','पढ़ा गया'):t('Unread','अपठित')} · {dateTime(n.created)}</small>
      <a href={'#community/'+n.issue} onClick={()=>void request('/citizen/local/notices/'+n.id,auth,{seen:true}).then(updated).catch(()=>{})}>{titles[n.category]?.[locale==='hi'?1:0]} · {n.action==='community_issue_published'?t('Help verify','जानकारी दें'):human(n.action)}</a></div>
      <button className="quiet-btn" onClick={()=>void task.run(async()=>{await request('/citizen/local/notices/'+n.id,auth,{seen:!n.seen});updated();})}>{n.seen?t('Mark unread','अपठित करें'):t('Mark read','पढ़ा हुआ करें')}</button></article>)}
    {!!before&&<button className="quiet-btn" onClick={()=>page(0)}>{t('Latest updates','नवीनतम सूचनाएँ')}</button>}
    {data?.next_before&&<button className="quiet-btn" onClick={()=>page(data.next_before!)}>{t('Earlier updates','पुरानी सूचनाएँ')}</button>}
    {!data&&!error&&<p role="status">{t('Loading local updates…','सूचनाएँ लोड हो रही हैं…')}</p>}</section>
    {(error||task.error)&&<p role="alert">{error||task.error} <button onClick={updated}>Retry</button></p>}</>;
}

function Observe({issue,token}:{issue:Issue;token:string}){
  const {locale}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi),task=useTask();
  const mine=issue.mine,[kind,choose]=useState(mine?.kind||''),[note,write]=useState(mine?.comment||''),[file,attach]=useState<File|null>(null);
  async function save(withdraw:boolean){
    await request('/citizen/local/issues/'+issue.id+'/contribution',{Authorization:'Bearer '+token},{
      kind:kind||'unsure',comment:note,revision:mine?.revision||0,photo:file?await readPhoto(file):null,withdraw});updated();
  }
  return <form className="local-panel" onSubmit={e=>{e.preventDefault();void task.run(()=>save(false));}}>
    <h2><MessageCircle/>{t('Your observation','आपकी जानकारी')}</h2>
    {mine&&<p role="status">{t('Your observation was saved','आपकी जानकारी सहेजी गई')} · {human(mine.state)}</p>}
    <fieldset className="local-options" disabled={task.busy}><legend>{t('What did you observe?','आपने क्या देखा?')}</legend>
      {kinds.map(([id,en,hi])=><label key={id}><input type="radio" name="observation" checked={kind===id} onChange={()=>choose(id)}/>{t(en,hi)}</label>)}</fieldset>
    <label>{t('Comment for the officer','अधिकारी के लिए टिप्पणी')}<textarea className="field" maxLength={600} value={note} onChange={e=>write(e.target.value)}/></label>
    <label>{t('Additional photograph','अतिरिक्त फ़ोटो')}<input className="field" type="file" accept="image/png,image/jpeg" onChange={e=>attach(e.target.files?.[0]||null)}/></label>
    {!!mine?.photo&&<small>{t('Photograph attached for officer review','फ़ोटो अधिकारी की समीक्षा हेतु संलग्न है')}</small>}
    <div className="local-actions"><button className="primary-link" disabled={!kind||task.busy}>{t('Save observation','जानकारी सहेजें')}</button>
      {mine&&mine.state!=='withdrawn'&&<button type="button" className="quiet-btn" disabled={task.busy} onClick={()=>void task.run(()=>save(true))}>{t('Withdraw','वापस लें')}</button>}</div>
    {task.error&&<p role="alert">{task.error}</p>}</form>;
}

export default function Community({issue}:{issue?:string}){
  const token=citizenToken(),{locale}=useInterface(),t=(en:string,hi:string)=>words(locale,en,hi);
  const {data,error}=useResource<Issue>(issue?'/citizen/local/issues/'+issue:'',token);
  return <main className="citizen-page local-page"><h1>{t('Local civic activity','स्थानीय नागरिक गतिविधि')}</h1>
    {!token?<p><a href="#profile" onClick={()=>workspaceSession.setItem('triveni-local-return',issue||'inbox')}>{t('Sign in to view your locality','अपने क्षेत्र की जानकारी के लिए प्रवेश करें')}</a></p>:
    !issue?<Inbox token={token}/>:<><a href="#community">← {t('Local notifications','स्थानीय सूचनाएँ')}</a>
      {error?<p role="alert">{error}</p>:!data?<p role="status">{t('Loading issue…','समस्या लोड हो रही है…')}</p>:<>
      <section className="local-panel"><small><MapPin size={16}/> {data.locality} · {dateTime(data.received)}</small>
        <h2>{titles[data.category]?.[locale==='hi'?1:0]||data.title}</h2><strong>{statusText[data.status]?.[locale==='hi'?1:0]||human(data.status)}</strong>
        <p>{data.source==='ai'?t('AI classification','एआई वर्गीकरण'):data.source==='rules'?t('Rules-based classification','नियम-आधारित वर्गीकरण'):t('Officer-reviewed classification','अधिकारी द्वारा समीक्षित वर्गीकरण')} · {titles[data.category]?.[locale==='hi'?1:0]||data.title}</p>
        {data.visual_summary&&<p>{t('AI-generated summary','एआई द्वारा तैयार सारांश')} · {data.visual_summary}</p>}
        {data.photo?<PrivateImage path={'/citizen/local/issues/'+issue+'/photo'} token={token} alt="Reviewed local infrastructure"/>:<small><Camera size={16}/> {t('No photograph cleared for sharing','साझा करने के लिए कोई स्वीकृत फ़ोटो नहीं')}</small>}
        <h3>{t('Community observations','स्थानीय लोगों की जानकारी')}</h3><div className="local-counts">{kinds.map(([id,en,hi])=><span key={id}>{t(en,hi)} <b>{data.counts[id]||0}</b></span>)}</div>
        <small>{t('Officers assess the evidence independently. Every report remains eligible for review.','अधिकारी साक्ष्य की स्वतंत्र समीक्षा करते हैं। हर शिकायत की समीक्षा की जा सकती है।')}</small></section>
      <Observe key={data.id+':'+(data.mine?.revision||0)} issue={data} token={token}/></>}</>}</main>;
}

type OfficerView={issue:{id:string;visible:number;held:number;photo_approved:number}|null;photo:{bytes:number;mime:string}|null;visual:{state:string;observations:string;model:string|null}|null;
  contributions:(Observation&{id:number;reference:string;updated:number})[]};
export function LocalEvidence({cid,token}:{cid:string;token:string}){
  const {staff}=useInterface();
  const path='/officer/cases/'+cid+'/local',{data,error}=useResource<OfficerView>(path,token),task=useTask();
  const [reason,setReason]=useState(''),[show,setShow]=useState(0);
  function moderate(action:string,contribution?:number,revision?:number){void task.run(async()=>{
    await request(path+'/moderate',{Authorization:'Bearer '+token},{action,reason,contribution,revision});updated();
  });}
  if(error)return <p role="alert">{error}</p>;
  if(!data||!data.issue&&!data.photo)return null;
  return <section className="local-panel"><h3>Community evidence and photo assessment</h3>
    {data.photo&&<p>Intake photograph · {Math.ceil(data.photo.bytes/1024)} KiB · {data.visual?.state==='provider_observed'?'AI-observed · '+JSON.parse(data.visual.observations).join(', '):
      data.visual?'Visual assessment requires officer review':'Visual assessment pending'}</p>}
    {data.photo&&<button className="quiet-btn" onClick={()=>void task.run(async()=>{
      const r=await fetch(api+path+'/original',{headers:{Authorization:'Bearer '+token},cache:'no-store'});if(!r.ok)throw Error('Original photograph unavailable.');
      const url=URL.createObjectURL(await r.blob()),link=document.createElement('a');link.href=url;link.download=cid+(data.photo?.mime==='image/png'?'.png':'.jpg');link.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
    })}>Download original private photograph</button>}
    {data.issue&&<><p>Local observations · {data.contributions.length}. The officer makes the decision.</p>
      <label>Moderation reason<input className="field" maxLength={240} value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <div className="local-actions"><button className="quiet-btn" disabled={reason.trim().length<5||task.busy} onClick={()=>moderate(data.issue!.held?'release':'hold')}>{data.issue.held?'Release local issue':'Hide local issue'}</button>
      {!!data.issue.visible&&data.photo&&<button className="quiet-btn" disabled={reason.trim().length<5||task.busy} onClick={()=>moderate(data.issue!.photo_approved?'hide_photo':'approve_photo')}>{data.issue.photo_approved?'Hide local photograph':'Clear reviewed photo for local sharing'}</button>}</div>
      {!!data.issue.visible&&data.photo&&!data.issue.photo_approved&&<small>Inspect for faces, licence plates, addresses and identifying details before clearing the photograph.</small>}
      {data.contributions.map(c=><article className="local-note" key={c.id}><strong>Community-reported · {human(c.kind)}</strong><small>{c.reference} · {dateTime(c.updated)} · {c.state}</small><p>{c.comment}</p>
        {!!c.photo&&<button className="quiet-btn" onClick={()=>setShow(show===c.id?0:c.id)}>View contributed photograph</button>}
        {show===c.id&&!!c.photo&&<PrivateImage path={path+'/evidence/'+c.id} token={token} alt="Private community evidence"/>}
        {c.state!=='withdrawn'&&<div className="local-actions">{['reviewed','flagged'].map(a=><button className="quiet-btn" key={a} disabled={reason.trim().length<5||task.busy} onClick={()=>moderate(a,c.id,c.revision)}>{a==='flagged'?'Flag':'Mark reviewed'}</button>)}
        {c.state==='reviewed'&&(staff?.role==='reviewer'||staff?.profile==='department_supervisor')&&<button className="quiet-btn" disabled={reason.trim().length<5||task.busy} onClick={()=>moderate('recognize',c.id,c.revision)}>Recognize useful evidence after verified repair</button>}</div>}</article>)}</>}
    {task.error&&<p role="alert">{task.error}</p>}</section>;
}
