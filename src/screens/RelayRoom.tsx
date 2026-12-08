import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { request } from '../lib/live';
import { dateTime, human, useTask } from '../lib/workflow';
import { useInterface, words } from '../lib/interface';
import { Button } from '../components/ui';

const Media=lazy(()=>import('./RoomMedia'));
type Member={room:string;uid:number;token:string;expires:number;rtc_configured:boolean};
type Line={id:number;at:number;note:string;actor:string;language:string;translation:string|null;reported_observations:{people_affected_evidence:string[];injury_observations:string[]}};
type Brief={incident_id:string;urgency:string;location:string|null;summary:string|null;summary_source:string;participants:string[];
  signals:{indicator:string;quote:string;at:number;source_id:number}[];messages:Line[];facts:{field:string;value:string;reason:string}[];missing:string[]};

export default function RelayRoom({cid,headers}:{cid:string;headers:Record<string,string>}){
  const {locale,staff}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);
  const [member,setMember]=useState<Member|null>(null),[brief,setBrief]=useState<Brief|null>(null);
  const [text,setText]=useState(''),[action,setAction]=useState('message'),[source,setSource]=useState('');
  const [lang,setLang]=useState('hi'),[field,setField]=useState('reported_injury'),[media,setMedia]=useState(false);
  const [sync,setSync]=useState(''),[listening,setListening]=useState(false);
  const speech=useRef<{stop:()=>void}|null>(null);
  const task=useTask(),base='/cases/'+cid+'/relay';
  const key=member?.token,room=member?.room,auth=headers.Authorization,owner=headers['X-Case-Token'];
  const h={...headers,'X-Room-Token':key||''};
  const reload=async()=>{if(member)setBrief(await request<Brief>(base+'/'+member.room,h));};
  useEffect(()=>{
    if(!room||!key)return;
    let active=true;
    const creds:Record<string,string>=auth?{Authorization:auth}:{'X-Case-Token':owner||''};
    const refresh=async()=>{try{
      const b=await request<Brief>(base+'/'+room,{...creds,'X-Room-Token':key});
      if(active){setBrief(b);setSync('');}
    }catch(e){if(active){setSync(e instanceof Error?e.message:'Connection interrupted');setMedia(false);}}};
    void refresh();const timer=window.setInterval(refresh,5000);
    return ()=>{active=false;clearInterval(timer);speech.current?.stop();};
  },[room,key,base,auth,owner]);
  function dictate(){
    type Voice={lang:string;start:()=>void;stop:()=>void;onresult:((e:{results:{transcript:string}[][]})=>void)|null;onerror:(()=>void)|null;onend:(()=>void)|null};
    const browser=window as unknown as {SpeechRecognition?:new()=>Voice;webkitSpeechRecognition?:new()=>Voice};
    const Engine=browser.SpeechRecognition||browser.webkitSpeechRecognition;
    if(!Engine){setSync(t('Dictation unavailable. Type your message.','बोलकर लिखना उपलब्ध नहीं है। संदेश लिखें।'));return;}
    if(listening){speech.current?.stop();return;}
    const rec=new Engine();rec.lang=lang==='en'?'en-IN':'hi-IN';
    rec.onresult=e=>setText(v=>(v+' '+Array.from(e.results).map(r=>r[0].transcript).join(' ')).trim().slice(0,800));
    rec.onerror=()=>{setSync(t('Microphone unavailable. Type your message.','माइक्रोफ़ोन उपलब्ध नहीं है। संदेश लिखें।'));setListening(false);};
    rec.onend=()=>setListening(false);speech.current=rec;
    try{rec.start();setListening(true);}catch{rec.onerror();}
  }
  async function join(){const m=await request<Member>(base+'/join',headers,{});setMedia(false);setBrief(null);setMember(m);setSync('');}
  async function finish(kind:string){await request(base+'/'+room,h,{action:kind});setMedia(false);setMember(null);setBrief(null);}
  return <section className="service-card space-y-3"><h3>{t('RELAY consultation','RELAY आपात संवाद')}</h3><a href="tel:112">{t('Immediate danger? Call 112','तत्काल खतरा? 112 पर कॉल करें')}</a>
    {!member?<Button disabled={task.busy} onClick={()=>void task.run(join)}>{t('Join private consultation','निजी संवाद से जुड़ें')}</Button>:<>
    <p>{t('Case text channel','शिकायत संदेश कक्ष')} · {brief?.participants.join(', ')||t('Connecting…','जुड़ रहा है…')}</p>
    {brief&&<><p>{brief.urgency} · {brief.location||t('Location unknown','स्थान अज्ञात')} · {brief.summary_source}</p><p>{brief.summary}</p>
    {brief.signals.map((s,i)=><p key={i}>{human(s.indicator)} · “{s.quote}” · {dateTime(s.at)}</p>)}
    <details><summary>Reported people, injury and missing information</summary>{brief.messages.map(m=><div key={m.id}>{Object.entries(m.reported_observations).flatMap(([field,quotes])=>quotes.map((q,i)=><p key={field+i}>{human(field)} · “{q}” · {dateTime(m.at)}</p>))}</div>)}<p>{brief.missing.join(' · ')}</p></details>
    {brief.facts.map((f,i)=><p key={i}>{human(f.field)} · {f.value} ({f.reason})</p>)}
    <ol>{brief.messages.slice(-15).map(m=><li key={m.id}><b>{m.actor}</b> · {m.language} · {dateTime(m.at)}<p>{m.note}</p>{m.translation&&<p>{m.translation}</p>}</li>)}</ol></>}
    <form className="space-y-2" onSubmit={e=>{e.preventDefault();void task.run(async()=>{await request(base+'/'+room,h,{action,note:text,
         ...(action==='correct'?{field,source_event:Number(source)}:{}),...(action==='interpret'?{source_event:Number(source),target_language:lang}:{})});setText('');await reload();});}}>
    {staff&&<label>{t('Update type','अपडेट का प्रकार')}<select className="field" value={action} onChange={e=>setAction(e.target.value)}>{['message','interpret','correct','handover'].map(k=><option key={k}>{k}</option>)}</select></label>}
    {['correct','interpret'].includes(action)&&<label>{t('Source message','मूल संदेश')}<select className="field" required value={source} onChange={e=>setSource(e.target.value)}><option value="">—</option>{brief?.messages.map(m=><option key={m.id} value={m.id}>{m.note}</option>)}</select></label>}
    {action==='correct'&&<select aria-label="Fact to correct" value={field} onChange={e=>setField(e.target.value)}>{['reported_injury','people_affected','location','incident_type'].map(k=><option key={k}>{k}</option>)}</select>}
    <label>{t('Speech or interpretation language','बोलने या अनुवाद की भाषा')}<select value={lang} onChange={e=>setLang(e.target.value)}>{['hi','en','awa','bho','hinglish'].map(k=><option key={k}>{k}</option>)}</select></label>
    {staff&&action==='interpret'&&<Button type="button" disabled={task.busy||source===''} onClick={()=>void task.run(async()=>{
      const d=await request<{text:string;uncertain:boolean}>(base+'/'+room+'/draft',h,{source_event:Number(source),target_language:lang});setText(d.text);
      setSync(d.uncertain?'AI draft flagged as uncertain. Verify the wording before saving.':'AI draft. Review and edit before saving.');
    })}>Draft translation for staff review</Button>}
    <label>{t('Consultation message','संवाद संदेश')}<textarea className="field" required maxLength={800} value={text} onChange={e=>setText(e.target.value)}/></label>
    <Button type="button" onClick={dictate}>{listening?t('Stop dictation','बोलना बंद करें'):t('Dictate','बोलकर लिखें')}</Button> <Button disabled={task.busy}>{t('Save update','अपडेट सहेजें')}</Button></form>
    {'speechSynthesis' in window&&brief?.messages.length?<Button onClick={()=>{speechSynthesis.cancel();const m=brief.messages.at(-1)!;const u=new SpeechSynthesisUtterance(m.translation||m.note);u.lang=lang==='en'?'en-IN':'hi-IN';speechSynthesis.speak(u);}}>{t('Read latest message aloud','नवीनतम संदेश सुनें')}</Button>:null}
    {member.rtc_configured?<>{media?<Suspense fallback={<p>Loading media…</p>}><Media path={base+'/'+room} headers={h}/></Suspense>:<Button onClick={()=>setMedia(true)}>{t('Connect live media','लाइव मीडिया से जुड़ें')}</Button>}</>:<p>{t('Live media unavailable. Text is available.','लाइव मीडिया अनुपलब्ध है। संदेश भेज सकते हैं।')}</p>}
    <div className="flex flex-wrap gap-2"><Button disabled={task.busy} onClick={()=>void task.run(()=>finish('leave'))}>{t('Leave room','कक्ष छोड़ें')}</Button><Button disabled={task.busy} onClick={()=>void task.run(()=>finish('end'))}>{t('End consultation','संवाद समाप्त करें')}</Button>
    {sync&&<Button onClick={()=>void task.run(join)}>{t('Reconnect','फिर जुड़ें')}</Button>}</div></>}
    {(sync||task.error)&&<p role="alert">{task.error||sync}</p>}</section>;
}
