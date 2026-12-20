import {useEffect,useRef,useState} from 'react';
import {Bell,X} from 'lucide-react';
import {citizenToken,headersFor,pathFor,receipts,request} from '../lib/live';
import type {LocalFeed} from '../screens/Community';
import {dateTime,human} from '../lib/workflow';
import {useInterface} from '../lib/interface';

type Notice={id:number;case_id:string;created:number;event:string;read:boolean;ack?:number|null;state?:string;local?:boolean;category?:string;urgency?:string;stage?:string};
type Feed={unread:number;items:Notice[]};
export default function NotificationBell(){
  const {staff,locale}=useInterface(),dialog=useRef<HTMLDialogElement>(null);
  const [feed,save]=useState<Feed>({unread:0,items:[]}),[error,fail]=useState(''),[version,refresh]=useState(0);
  const [badges,setBadges]=useState(localStorage.getItem('triveni-notifications')!=='false');
  useEffect(()=>{const clear=()=>{save({unread:0,items:[]});refresh(v=>v+1);dialog.current?.close();};window.addEventListener('triveni-account',clear);return()=>window.removeEventListener('triveni-account',clear);},[]);
  useEffect(()=>{const close=()=>dialog.current?.close();window.addEventListener('hashchange',close);return()=>window.removeEventListener('hashchange',close);},[]);
  useEffect(()=>{const f=()=>setBadges(localStorage.getItem('triveni-notifications')!=='false');window.addEventListener('triveni-preferences',f);return()=>window.removeEventListener('triveni-preferences',f);},[]);
  useEffect(()=>{let alive=true,busy=false;
    async function load(){if(busy)return;busy=true;try{
      const sources=staff?[request<Feed>('/officer/notice-feed',{Authorization:'Bearer '+staff.token})]:receipts().map(t=>request<Feed>(pathFor(t)+'/notices',headersFor(t)));
      if(!staff&&citizenToken())sources.push(request<LocalFeed>('/citizen/local',{Authorization:'Bearer '+citizenToken()}).then(f=>({
        unread:f.unread,items:f.items.map(n=>({id:n.id,case_id:n.issue,event:n.action,read:!!n.seen,created:n.created,local:true,category:n.category}))})));
      const results=await Promise.allSettled(sources);
      const parts=results.flatMap(r=>r.status==='fulfilled'?[r.value]:[]);
      if(alive){save({unread:parts.reduce((n,p)=>n+p.unread,0),items:parts.flatMap(p=>p.items).sort((a,b)=>b.created-a.created)});fail(parts.length===results.length?'':'Some updates could not be loaded.');}
    }catch{if(alive)fail('Updates unavailable. Retry after reconnecting.');}finally{busy=false;}}
    void load();const timer=setInterval(load,30000);window.addEventListener('triveni-record-updated',load);
    window.addEventListener('focus',load);return()=>{alive=false;clearInterval(timer);window.removeEventListener('focus',load);window.removeEventListener('triveni-record-updated',load);};
  },[staff,version]);
  async function mark(){try{
    if(staff)await request('/officer/notice-feed/read',{Authorization:'Bearer '+staff.token},{through:Math.max(...feed.items.map(i=>i.id))});
    const local=feed.items.filter(n=>n.local);
    if(!staff&&citizenToken()&&local.length)await request('/citizen/local/read-through',{Authorization:'Bearer '+citizenToken()},{through:Math.max(...local.map(n=>n.id))});
    if(!staff)for(const t of receipts()){const ids=feed.items.filter(n=>'/cases/'+n.case_id===pathFor(t)).map(n=>n.id);if(ids.length)await request(pathFor(t)+'/notices/read',headersFor(t),{through:Math.max(...ids)});}
    refresh(v=>v+1);
  }catch{fail('Read state could not be saved.');}}
  return <><button type="button" className="icon-control" aria-label={locale==='hi'?'सूचनाएँ':'Notifications'} onClick={()=>{dialog.current?.showModal();refresh(v=>v+1);}}><Bell size={19}/>{badges&&feed.unread>0&&<span className="notice-count">{feed.unread>9?'9+':feed.unread}</span>}</button>
    <dialog ref={dialog} className="notification-dialog"><button aria-label="Close updates" className="icon-control close-btn" onClick={()=>dialog.current?.close()}><X/></button><h2>Recent updates</h2>
    {error&&<p role="alert">{error} <button onClick={()=>refresh(v=>v+1)}>Retry</button></p>}
    {!!feed.unread&&<button className="quiet-btn" onClick={()=>void mark()}>Mark all as read ({feed.unread})</button>}
    {!feed.items.length&&!error&&<p>No updates for this workspace yet.</p>}
    {feed.items.map(n=><article key={n.case_id+'/'+n.id}><a href={'#'+(n.local?'community':staff?'desk':'history')+'/'+n.case_id} onClick={()=>{dialog.current?.close();if(n.local)void request('/citizen/local/notices/'+n.id,{Authorization:'Bearer '+citizenToken()},{seen:true}).then(()=>refresh(v=>v+1)).catch(()=>{});}}>{human(n.event)}</a> · {n.read?'Read':'Unread'}<small>{dateTime(n.created)} · {n.case_id} · {[n.category,n.urgency,n.stage].filter((v):v is string=>!!v).map(human).join(' · ')}</small>
    {staff&&n.ack==null&&<button onClick={()=>void request('/officer/notifications/'+n.id+'/ack',{Authorization:'Bearer '+staff.token},{}).then(()=>refresh(v=>v+1)).catch(()=>fail('Acknowledgment failed.'))}>Acknowledge</button>}{staff&&n.ack!=null&&<small>Acknowledged</small>}</article>)}</dialog></>;
}
