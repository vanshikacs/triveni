import { createContext, useContext } from 'react';
export type Locale='en'|'hi';
export type Staff={token:string;role:'desk'|'officer'|'reviewer';identity:string;department:string|null;profile?:string};
export const InterfaceContext=createContext({locale:'en' as Locale, setLocale:(_v:Locale)=>{}, staff:null as Staff|null});
export const useInterface=()=>useContext(InterfaceContext);
export const words=(locale:Locale,en:string,hi:string)=>locale==='hi'?hi:en;
let voiceRequestedAt=0;
export function requestVoiceEntry(){voiceRequestedAt=Date.now();}
export function takeVoiceEntry(){
  const recent=voiceRequestedAt>0&&Date.now()-voiceRequestedAt<15000;
  voiceRequestedAt=0;
  return recent;
}
