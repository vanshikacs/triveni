import { presentation, rememberedDeviceKey, workspaceSession } from '../lib/workspace';
import RecognitionRank from './Rank';
import { useEffect, useState } from 'react';
import { Button } from '../components/ui';
import { headersFor,pathFor,receipts,restoreWallet,request,type Ticket } from '../lib/live';
import { useTask } from '../lib/workflow';
import { useInterface,words } from '../lib/interface';

export default function CitizenAccount(){
  const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);
  const [alias,setAlias]=useState(''),[password,setPassword]=useState(''),[create,setCreate]=useState(false);
  const [token,setToken]=useState(()=>workspaceSession.getItem('triveni-citizen-session')||''),[msg,setMsg]=useState('');
  const [recovering,setRecovering]=useState(false),[code,setCode]=useState(''),[issued,setIssued]=useState('');
  const task=useTask();
  const [visible,setVisible]=useState(false);
  useEffect(()=>{
    const target=workspaceSession.getItem('triveni-receipt-return');
    if(!target||!token||issued)return;
    workspaceSession.removeItem('triveni-receipt-return');
    if(receipts().some(ticket=>pathFor(ticket).slice(7)===target))location.hash='#history/'+target;
    else location.hash='#history';
  },[token,issued]);
  useEffect(()=>{const target=workspaceSession.getItem('triveni-local-return');if(!target||!token||issued)return;
    workspaceSession.removeItem('triveni-local-return');
    if(target==='inbox'||/^LI-[a-f0-9]{32}$/.test(target))location.hash=target==='inbox'?'#community':'#community/'+target;
  },[token,issued]);
  useEffect(()=>{
    const update=()=>setToken(workspaceSession.getItem('triveni-citizen-session')||'');
    window.addEventListener('triveni-account',update);
    return ()=>window.removeEventListener('triveni-account',update);
  },[]);
  return <section className="service-card"><h2>{t('Private citizen account','निजी नागरिक खाता')}</h2>
  {token&&workspaceSession.getItem('triveni-citizen-alias')&&<p>{t('Signed in as','प्रवेश किया है')} <strong>{workspaceSession.getItem('triveni-citizen-alias')}</strong></p>}
  {workspaceSession.getItem('triveni-account-expired')&&<p role="status">{t('Your session expired. Sign in to save complaints to your account.','आपका सत्र समाप्त हो गया है। खाते में शिकायतें सहेजने के लिए प्रवेश करें।')} <button className="quiet-btn" onClick={()=>{workspaceSession.removeItem('triveni-account-expired');setMsg(t('Continuing as a guest.','अतिथि के रूप में जारी है।'));}}>{t('Continue as guest','अतिथि के रूप में जारी रखें')}</button></p>}
  {issued&&<section className="panel p-4"><h3>{t('Save your recovery code','अपना रिकवरी कोड सहेजें')}</h3><p>{t('Keep this code privately with your account alias. You need both to reset your passphrase.','इस कोड और खाता नाम को सुरक्षित रखें। पासफ़्रेज़ बदलने के लिए दोनों चाहिए।')}</p><code className="break-all">{issued}</code><p><button onClick={()=>setIssued('')}>{t('I saved the code','मैंने कोड सहेज लिया है')}</button></p></section>}
  {token?<><RecognitionRank compact token={token} version={msg}/><p>{t('New complaints are saved to your account. You can also link earlier guest receipts from this tab.','नई शिकायतें आपके खाते में सहेजी जाती हैं। इस टैब की पुरानी अतिथि रसीदें भी जोड़ सकते हैं।')}</p>
    {presentation&&<p><a className="review-link" href="#community">{t('Choose your locality and enable device notifications','अपना क्षेत्र चुनें और डिवाइस सूचनाएँ चालू करें')}</a></p>}
    <Button disabled={task.busy} onClick={()=>void task.run(async()=>{
      let count=0;for(const ticket of receipts()){await request('/citizen/wallet/'+pathFor(ticket).slice(7),{Authorization:'Bearer '+token,...headersFor(ticket)},{});count++;}
      setMsg(t('Receipts linked','रसीदें जोड़ी गईं')+' · '+count);})}>{t('Link my receipts','मेरी रसीदें जोड़ें')}</Button>
    <details><summary>{t('Replace recovery code','रिकवरी कोड बदलें')}</summary><p>{t('Replacing the code invalidates your previous code.','पुराना कोड निष्क्रिय हो जाएगा।')}</p><Button disabled={task.busy} onClick={()=>void task.run(async()=>{
      const result=await request<{recovery_code:string}>('/citizen/recovery-code',{Authorization:'Bearer '+token},{});
      setIssued(result.recovery_code);
    })}>{t('Issue replacement code','नया कोड जारी करें')}</Button></details>
    <Button disabled={task.busy} onClick={()=>void task.run(async()=>{await request('/citizen/logout',{Authorization:'Bearer '+token},{});
      localStorage.removeItem(rememberedDeviceKey);
      for(const k of ['triveni-citizen-session','triveni-citizen-alias','triveni-case-wallet-v1','triveni-current-receipt-v2','triveni-opt-in-draft','triveni-guest-preferences'])workspaceSession.removeItem(k);
      workspaceSession.setItem('triveni-personal-account','1');setIssued('');setToken('');setCreate(false);setRecovering(false);window.dispatchEvent(new Event('triveni-account'));setMsg('');})}>{t('Sign out and clear tab receipts','साइन आउट और टैब की रसीदें साफ़ करें')}</Button></>:
    <form onSubmit={e=>{e.preventDefault();void task.run(async()=>{
      if(recovering||create){
        const response=await request<{recovery_code:string}>(recovering?'/citizen/recover':'/citizen/register',{},recovering?{alias,password,recovery_code:code.trim()}:{alias,password});
        setIssued(response.recovery_code);setCode('');setRecovering(false);setCreate(false);
      }
      const result=await request<{token:string;receipts:Ticket[]}>('/citizen/login',{},{alias:alias.trim(),password,remember_device:true});setPassword('');
      localStorage.setItem(rememberedDeviceKey,crypto.randomUUID());
      workspaceSession.setItem('triveni-citizen-alias',alias.trim().toLowerCase());
      restoreWallet(result.receipts);workspaceSession.removeItem('triveni-account-expired');workspaceSession.setItem('triveni-personal-account','1');workspaceSession.setItem('triveni-citizen-session',result.token);setToken(result.token);window.dispatchEvent(new Event('triveni-account'));setMsg(t('Recovered receipts','वापस मिली रसीदें')+' · '+result.receipts.length);});}}>
    {presentation&&!recovering&&<fieldset><legend>{t('Account access','खाता प्रवेश')}</legend><label><input type="radio" name="citizen-mode" checked={!create} onChange={()=>setCreate(false)}/> {t('Sign in','प्रवेश करें')}</label> <label><input type="radio" name="citizen-mode" checked={create} onChange={()=>setCreate(true)}/> {t('Create a new account','नया खाता बनाएँ')}</label></fieldset>}
    <label>{t('Account alias','खाता नाम')}<input required className="field" autoComplete="username" autoCapitalize="none" spellCheck={false} minLength={presentation?2:3} maxLength={40} pattern="[A-Za-z0-9_\-]+" value={alias} onChange={e=>setAlias(e.target.value)}/></label>
    <label>{presentation?t('Passphrase or demo PIN','पासफ़्रेज़ या डेमो पिन'):recovering?t('New passphrase (12+ characters)','नया पासफ़्रेज़ (12 या अधिक अक्षर)'):t('Passphrase (12+ characters)','पासफ़्रेज़ (12 या अधिक अक्षर)')}<input required className="field" type={visible?'text':'password'} inputMode={presentation&&!create&&!recovering&&['citizen_a','citizen_b'].includes(alias.trim().toLowerCase())?'numeric':'text'} autoComplete={create||recovering?'new-password':'current-password'} minLength={presentation?4:12} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/></label>
    {presentation&&create&&<small>{t('Choose an account alias of at least 2 characters and a PIN or passphrase of at least 4 characters.','कम से कम 2 अक्षरों का खाता नाम और कम से कम 4 अक्षरों का पिन या पासफ़्रेज़ चुनें।')}</small>}
    <button type="button" aria-pressed={visible} className="quiet-btn" onClick={()=>setVisible(!visible)}>{visible?t('Hide passphrase','पासफ़्रेज़ छिपाएँ'):t('Show passphrase','पासफ़्रेज़ दिखाएँ')}</button>
    {recovering?<label>{t('Saved recovery code','सहेजा गया रिकवरी कोड')}<input required className="field" type="password" autoComplete="off" value={code} onChange={e=>setCode(e.target.value)} /></label>:!presentation&&<label><input type="checkbox" checked={create} onChange={e=>setCreate(e.target.checked)}/> {t('Create a new account','नया खाता बनाएँ')}</label>}
    <Button disabled={task.busy}>{recovering?t('Reset passphrase','पासफ़्रेज़ बदलें'):presentation&&create?t('Create account','खाता बनाएँ'):t('Continue','जारी रखें')}</Button>
    <button type="button" disabled={task.busy} className="quiet-btn" onClick={()=>{setCreate(false);setRecovering(!recovering);setPassword('');setCode('');}}>{recovering?t('Back to sign in','प्रवेश पर वापस जाएँ'):t('Use a recovery code','रिकवरी कोड इस्तेमाल करें')}</button></form>}
    <p role="status">{msg}</p>{task.error&&<p role="alert">{task.error}</p>}</section>;
}
