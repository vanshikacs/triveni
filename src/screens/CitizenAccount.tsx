import { workspaceSession } from '../lib/workspace';
import RecognitionRank from './Rank';
import { useState } from 'react';
import { Button } from '../components/ui';
import { headersFor,pathFor,receipts,remember,request,type Ticket } from '../lib/live';
import { useTask } from '../lib/workflow';
import { useInterface,words } from '../lib/interface';

export default function CitizenAccount(){
  const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);
  const [alias,setAlias]=useState(''),[password,setPassword]=useState(''),[create,setCreate]=useState(false);
  const [token,setToken]=useState(()=>workspaceSession.getItem('triveni-citizen-session')||''),[msg,setMsg]=useState('');
  const task=useTask();
  return <section className="service-card"><h2>{t('Private citizen account','निजी नागरिक खाता')}</h2>
  {token?<><RecognitionRank compact token={token} version={msg}/><p>{t('Save receipts from this tab to recover them on your next sign-in.','अगली बार प्रवेश पर पाने के लिए इस टैब की रसीदें सहेजें।')}</p>
    <Button disabled={task.busy} onClick={()=>void task.run(async()=>{
      let count=0;for(const ticket of receipts()){await request('/citizen/wallet/'+pathFor(ticket).slice(7),{Authorization:'Bearer '+token,...headersFor(ticket)},{});count++;}
      setMsg(t('Receipts linked','रसीदें जोड़ी गईं')+' · '+count);})}>{t('Link my receipts','मेरी रसीदें जोड़ें')}</Button>
    <Button onClick={()=>void task.run(async()=>{try{await request('/citizen/logout',{Authorization:'Bearer '+token},{});}finally{
      for(const k of ['triveni-citizen-session','triveni-case-wallet-v1','triveni-current-receipt-v2','triveni-opt-in-draft','triveni-guest-preferences'])workspaceSession.removeItem(k);
      setToken('');window.dispatchEvent(new Event('triveni-account'));setMsg('');}})}>{t('Sign out and clear tab receipts','साइन आउट और टैब की रसीदें साफ़ करें')}</Button></>:
    <form onSubmit={e=>{e.preventDefault();void task.run(async()=>{if(create)await request('/citizen/register',{},{alias,password});
      const result=await request<{token:string;receipts:Ticket[]}>('/citizen/login',{},{alias,password});setPassword('');
      for(const r of result.receipts)remember(r);workspaceSession.setItem('triveni-citizen-session',result.token);setToken(result.token);window.dispatchEvent(new Event('triveni-account'));setMsg(t('Recovered receipts','वापस मिली रसीदें')+' · '+result.receipts.length);});}}>
    <label>{t('Account alias','खाता नाम')}<input required className="field" autoComplete="username" minLength={3} maxLength={40} pattern="[A-Za-z0-9_\-]+" value={alias} onChange={e=>setAlias(e.target.value)}/></label>
    <label>{t('Passphrase (12+ characters)','पासफ़्रेज़ (12 या अधिक अक्षर)')}<input required className="field" type="password" autoComplete={create?'new-password':'current-password'} minLength={12} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/></label>
    <label><input type="checkbox" checked={create} onChange={e=>setCreate(e.target.checked)}/> {t('Create a new account','नया खाता बनाएँ')}</label><Button disabled={task.busy}>{t('Continue','जारी रखें')}</Button></form>}
    <p role="status">{msg}</p>{task.error&&<p role="alert">{task.error}</p>}</section>;
}
