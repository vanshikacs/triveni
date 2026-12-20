import { hostedJury, rememberedDeviceKey, workspaceSession } from './lib/workspace';
import { resumeCitizen, restoreWallet } from './lib/live';
import { Component, StrictMode, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App';
import { StoreProvider } from './lib/store';
import { ToastProvider } from './components/ui';

class Recovery extends Component<{ children:ReactNode },{ failed:boolean }> {
  state={failed:false};
  static getDerivedStateFromError(){ return {failed:true}; }
  render(){return this.state.failed?<section className="p-6"><h1>The workspace could not load.</h1>
    <p>Use your saved receipt after reconnecting.</p><p><a href="tel:112">Emergency 112</a> · <a href="tel:1076">1076</a> · <a href="https://jansunwai.up.nic.in/">Jansunwai</a></p>
    <button className="underline" onClick={()=>window.location.reload()}>Reload TRIVENI</button></section>:this.props.children;}
}

if(!hostedJury && import.meta.env.PROD && 'serviceWorker' in navigator){
  window.addEventListener('load',()=>{void navigator.serviceWorker.register(import.meta.env.BASE_URL+'sw.js').catch(()=>{});});
}

window.addEventListener('online',()=>{void resumeCitizen();});
window.addEventListener('storage',event=>{
  if(event.key!==rememberedDeviceKey)return;
  workspaceSession.removeItem('triveni-citizen-session');
  workspaceSession.removeItem('triveni-current-receipt-v2');
  workspaceSession.removeItem('triveni-case-wallet-v1');
  restoreWallet([]);
  window.location.reload();
});
void resumeCitizen().finally(()=>createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Recovery><ToastProvider>
      <StoreProvider>
        <App />
      </StoreProvider>
    </ToastProvider></Recovery>
  </StrictMode>,
));
