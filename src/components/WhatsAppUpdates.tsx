import {useEffect,useState} from 'react';
import {request} from '../lib/live';
import {dateTime,human,useTask} from '../lib/workflow';

export type WhatsAppUpdate={event:string;state:string;created:number};
type Preferences={linked:boolean;enabled:boolean;updates:WhatsAppUpdate[];channel:{mode:string;open_url:string|null;join_instruction:string|null}};
const labels:Record<string,string>={
  queued:'Queued',sending:'Submitting',accepted:'Accepted by Twilio',provider_sending:'Sending',sent:'Sent',
  delivered:'Delivered',read:'Read',failed:'Failed',undelivered:'Failed delivery',unknown:'Delivery unconfirmed',
  channel_unavailable:'Awaiting channel availability',template_unavailable:'Website only · no eligible WhatsApp template',
  opted_out:'Updates disabled',superseded:'No longer applicable',simulation_only:'Demonstration only',
};
export function DeliveryHistory({updates}:{updates:WhatsAppUpdate[]}) {
  return updates.length?<ul>{updates.map((u,i)=><li key={i}><strong>{human(u.event)}</strong> · {labels[u.state]||human(u.state)} · {dateTime(u.created)}</li>)}</ul>
    :<p>No WhatsApp notifications recorded for this receipt.</p>;
}

export default function WhatsAppUpdates({cid,token}:{cid?:string;token?:string}) {
  const [open,setOpen]=useState(false),[number,setNumber]=useState(''),[consent,setConsent]=useState(false);
  const [data,setData]=useState<Preferences>(),[code,setCode]=useState(''),[refresh,setRefresh]=useState(0),[error,setError]=useState('');
  const task=useTask(),path='/janvaani/twilio/cases/'+cid;
  useEffect(()=>{
    setData(undefined);setCode('');setError('');
    if(!cid){setNumber('');setConsent(false);}
  },[cid,token]);
  useEffect(()=>{
    if(!open||!cid||!token)return;
    const controller=new AbortController();
    request<Preferences>(path+'/preferences',{'X-Case-Token':token},undefined,controller.signal)
      .then(result=>{if(!controller.signal.aborted){setData(result);setError('');if(result.linked){setCode('');setNumber('');}}})
      .catch(()=>{if(!controller.signal.aborted)setError('Could not load WhatsApp preferences.');});
    return ()=>controller.abort();
  },[cid,token,path,open,refresh]);
  const headers={'X-Case-Token':token||''};
  return <details className="channel-card" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>Receive updates on WhatsApp</summary>
    {data?.linked?<label><input type="checkbox" checked={data.enabled} disabled={task.busy} onChange={e=>{
      const enabled=e.target.checked;
      setData({...data,enabled});
      void task.run(async()=>{
        try{await request(path+'/preferences',headers,{enabled});setRefresh(n=>n+1);}
        catch(error){setData(data);throw error;}
      });
    }}/> Receive complaint-related messages on my verified number</label>:
      <><label>WhatsApp number<input type="tel" className="field" autoComplete="tel" maxLength={40} value={number} onChange={e=>setNumber(e.target.value)} placeholder="Indian mobile or +country code"/></label>
        <label><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/> I agree to receive WhatsApp messages about this complaint. I can turn them off at any time.</label>
        {!cid?<p>Register your complaint, then verify your number from this receipt.</p>:
          data?.channel.open_url&&<button type="button" disabled={task.busy||!consent||!number.trim()} onClick={()=>void task.run(async()=>{
            const link=await request<{code:string}>(path+'/link',headers,{number,consent});setCode(link.code);
          })}>Create verification code</button>}
        {code&&data?.channel.open_url&&<p>From the number you entered, send <code>LINK {code}</code> within ten minutes.{' '}
          <a href={data.channel.open_url+'?text='+encodeURIComponent('LINK '+code)} target="_blank" rel="noreferrer">Open WhatsApp</a></p>}
      </>}
    {data?.channel.mode==='sandbox'&&<p>Twilio Sandbox · {data.channel.join_instruction||'Join the test Sandbox using its account-specific invitation first.'}</p>}
    {data?.channel.mode==='unconfigured'&&<p>WhatsApp is currently unavailable. You can track this complaint on the website.</p>}
    {cid&&<button type="button" onClick={()=>setRefresh(n=>n+1)}>{code?'Check verification':'Refresh WhatsApp status'}</button>}
    {(task.error||error)&&<p role="alert">{task.error||error}</p>}
    {data&&<details><summary>WhatsApp update history</summary><DeliveryHistory updates={data.updates}/></details>}
  </details>;
}
